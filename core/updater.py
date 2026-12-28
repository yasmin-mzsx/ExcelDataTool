# -*- coding: utf-8 -*-
"""
全应用公共更新服务。

负责：
- 调用当前渠道 API 检查 Release；
- 后台下载 EXE 并回报进度；
- 生成 Windows 批处理，备份、替换、回滚并重启程序。

本模块不依赖 Excel 业务界面，Qt 部分仅使用 QThread/Signal。
"""

import json
import os
import sys
import tempfile
import urllib.request
import ssl
from pathlib import Path

import certifi
from PySide6.QtCore import QThread, Signal

from core.version import APP_VERSION, get_channel_config
from core.update_providers import create_provider


HTTP_TIMEOUT = 15
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())


class UpdateDownloadError(RuntimeError):
    """下载包校验或网络请求失败，错误信息可直接展示给用户。"""


class AppUpdater:
    """不绑定具体业务模块的应用级更新服务。"""

    def __init__(self, channel: str | None = None):
        config = get_channel_config(channel)
        self.channel_name = config["name"]
        self.provider = create_provider(
            config["name"],
            config["owner"],
            config["repository"],
        )

    def fetch_latest_release(self) -> dict:
        """同步请求并解析最新 Release；调用方应放在后台线程中。"""
        request = self.provider.build_request(self.provider.release_api_url)
        with urllib.request.urlopen(
            request,
            timeout=HTTP_TIMEOUT,
            context=SSL_CONTEXT,
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))

        if not isinstance(payload, dict):
            raise ValueError("Release 接口返回格式不正确")

        return self.provider.parse_release(payload)

    def download_update(self, asset_url: str, progress_callback=None) -> str:
        """流式下载更新包，成功后返回临时 EXE 路径。"""
        fd, tmp_path = tempfile.mkstemp(
            prefix="ExcelDataTool_update_",
            suffix=".exe",
        )
        os.close(fd)

        total = 0
        try:
            request = self.provider.build_request(asset_url)
            with urllib.request.urlopen(
                request,
                timeout=HTTP_TIMEOUT,
                context=SSL_CONTEXT,
            ) as response:
                total = int(response.headers.get("Content-Length", 0))
                downloaded = 0

                with open(tmp_path, "wb") as output:
                    while True:
                        chunk = response.read(1024 * 256)
                        if not chunk:
                            break

                        output.write(chunk)
                        downloaded += len(chunk)

                        if progress_callback is None:
                            continue
                        if total > 0:
                            progress_callback(
                                min(100, int(downloaded * 100 / total))
                            )
                        else:
                            progress_callback(50)

            local_size = os.path.getsize(tmp_path)
            if local_size <= 0:
                raise UpdateDownloadError("下载更新包为空文件，已中止更新")

            if total > 0 and local_size != total:
                raise UpdateDownloadError(
                    f"更新包不完整（已下载 {local_size} / 共 {total} 字节），已中止更新"
                )

            if progress_callback is not None:
                progress_callback(100)
            return tmp_path

        except UpdateDownloadError:
            self._remove_file(tmp_path)
            raise
        except Exception as exc:
            self._remove_file(tmp_path)
            raise UpdateDownloadError(f"下载更新包失败：{exc}") from exc

    @staticmethod
    def _remove_file(path: str) -> None:
        try:
            if path and os.path.exists(path):
                os.remove(path)
        except OSError:
            pass


class CheckUpdateWorker(QThread):
    """后台检查更新线程。"""

    sig_result = Signal(bool, str, str, str, str)

    def __init__(self, parent=None, channel: str | None = None):
        super().__init__(parent)
        self.channel = channel

    def run(self):
        try:
            result = AppUpdater(self.channel).fetch_latest_release()
            self.sig_result.emit(
                result["has_update"],
                result["latest_version"],
                result["notes"],
                result["asset_url"],
                result["message"],
            )
        except Exception as exc:
            self.sig_result.emit(
                False,
                APP_VERSION,
                "",
                "",
                f"检查更新失败：{exc}",
            )


class DownloadUpdateWorker(QThread):
    """后台下载更新线程。"""

    sig_progress = Signal(int)
    sig_finished = Signal(bool, str, str)

    def __init__(self, asset_url: str, parent=None, channel: str | None = None):
        super().__init__(parent)
        self.asset_url = asset_url
        self.channel = channel

    def run(self):
        try:
            tmp_path = AppUpdater(self.channel).download_update(
                self.asset_url,
                self.sig_progress.emit,
            )
            self.sig_finished.emit(True, tmp_path, "下载完成")
        except Exception as exc:
            self.sig_finished.emit(False, "", str(exc))


def prepare_update_script(new_exe_path: str, old_pid: int | None = None) -> str:
    """生成 onefile EXE 安全替换批处理脚本。"""
    old_exe = Path(sys.executable).resolve()
    new_exe = Path(new_exe_path).resolve()
    backup_exe = old_exe.with_suffix(old_exe.suffix + ".bak")
    bat_path = Path(tempfile.gettempdir()) / "ExcelDataTool_apply_update.bat"
    pid = int(old_pid or os.getpid())

    bat_content = f'''@echo off
chcp 65001 >nul
setlocal EnableExtensions
set "OLD_EXE={old_exe}"
set "NEW_EXE={new_exe}"
set "BACKUP_EXE={backup_exe}"
set "OLD_PID={pid}"
set "APP_NAME={old_exe.stem}"

:: Wait for the exact old process to exit. Never force replacement on timeout.
set /a WAIT_COUNT=0
:WAIT_OLD_PROCESS
powershell -NoProfile -Command "if (Get-Process -Id %OLD_PID% -ErrorAction SilentlyContinue) {{ exit 1 }} else {{ exit 0 }}" >nul 2>nul
if not errorlevel 1 goto OLD_PROCESS_EXITED
set /a WAIT_COUNT+=1
if %WAIT_COUNT% GEQ 120 goto WAIT_FAILED
timeout /t 1 /nobreak >nul
goto WAIT_OLD_PROCESS

:OLD_PROCESS_EXITED
if exist "%BACKUP_EXE%" del /F /Q "%BACKUP_EXE%" >nul 2>nul
copy /Y "%OLD_EXE%" "%BACKUP_EXE%" >nul
if errorlevel 1 goto REPLACE_FAILED
copy /Y "%NEW_EXE%" "%OLD_EXE%" >nul
if errorlevel 1 goto ROLLBACK

for %%A in ("%NEW_EXE%") do set "NEW_SIZE=%%~zA"
for %%B in ("%OLD_EXE%") do set "OLD_SIZE=%%~zB"
if not "%NEW_SIZE%"=="%OLD_SIZE%" goto ROLLBACK
if "%OLD_SIZE%"=="0" goto ROLLBACK

:: Start the new build as a fresh PyInstaller instance.
set "PYINSTALLER_RESET_ENVIRONMENT=1"
start "" "%OLD_EXE%"

:: Keep the backup until the new process is detected.
set /a START_COUNT=0
:WAIT_NEW_PROCESS
powershell -NoProfile -Command "if (Get-Process -Name '%APP_NAME%' -ErrorAction SilentlyContinue) {{ exit 0 }} else {{ exit 1 }}" >nul 2>nul
if not errorlevel 1 goto UPDATE_SUCCESS
set /a START_COUNT+=1
if %START_COUNT% GEQ 15 goto ROLLBACK
timeout /t 1 /nobreak >nul
goto WAIT_NEW_PROCESS

:UPDATE_SUCCESS
del /F /Q "%BACKUP_EXE%" >nul 2>nul
goto CLEANUP

:ROLLBACK
if exist "%BACKUP_EXE%" (
    copy /Y "%BACKUP_EXE%" "%OLD_EXE%" >nul
    if not errorlevel 1 del /F /Q "%BACKUP_EXE%" >nul 2>nul
)
goto CLEANUP

:REPLACE_FAILED
if exist "%BACKUP_EXE%" del /F /Q "%BACKUP_EXE%" >nul 2>nul
goto CLEANUP

:WAIT_FAILED
echo [%date% %time%] Update cancelled: old PID %OLD_PID% did not exit.>>"%TEMP%\\ExcelDataTool_update.log"
goto CLEANUP

:CLEANUP
if exist "%NEW_EXE%" del /F /Q "%NEW_EXE%" >nul 2>nul
if exist "%~f0" del /F /Q "%~f0" >nul 2>nul
endlocal
'''
    bat_path.write_text(bat_content, encoding="utf-8")
    return str(bat_path)


def launch_update_and_exit(new_exe_path: str):
    """生成批处理并退出当前程序，由批处理完成替换和重启。"""
    old_pid = os.getpid()
    bat_path = prepare_update_script(new_exe_path, old_pid=old_pid)
    os.startfile(bat_path)
    sys.exit(0)
