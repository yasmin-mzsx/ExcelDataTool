# -*- coding: utf-8 -*-
"""应用级更新弹窗与更新流程控制器。"""

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QMessageBox,
    QProgressBar,
    QTextBrowser,
    QVBoxLayout,
)

from core.updater import (
    CheckUpdateWorker,
    DownloadUpdateWorker,
    launch_update_and_exit,
)
from core.version import APP_VERSION


class UpdateDialog(QDialog):
    """显示版本信息、更新说明和下载进度。"""

    download_requested = Signal()

    def __init__(self, latest_version: str, notes: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("发现新版本")
        self.setModal(True)
        self.resize(460, 340)
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(12)

        title_label = QLabel(f"发现新版本  v{latest_version}")
        title_label.setStyleSheet(
            "font-size: 15pt; font-weight: 700; color: #172B4D;"
        )
        layout.addWidget(title_label)

        current_label = QLabel(f"当前版本：v{APP_VERSION}")
        current_label.setStyleSheet("color: #718096;")
        layout.addWidget(current_label)

        layout.addWidget(QLabel("更新日志："))
        self.notes_view = QTextBrowser()
        self.notes_view.setReadOnly(True)
        self.notes_view.setPlaceholderText("（本次发布未填写更新日志）")
        self.notes_view.setPlainText(notes or "")
        self.notes_view.setMaximumHeight(120)
        layout.addWidget(self.notes_view, 1)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #52657F;")
        layout.addWidget(self.status_label)

        self.buttons = QDialogButtonBox()
        self.later_button = self.buttons.addButton(
            "稍后再说", QDialogButtonBox.RejectRole
        )
        self.update_button = self.buttons.addButton(
            "立即更新", QDialogButtonBox.AcceptRole
        )
        self.update_button.setObjectName("primaryButton")
        self.buttons.rejected.connect(self.reject)
        self.buttons.accepted.connect(self.download_requested.emit)
        layout.addWidget(self.buttons)

    def set_downloading(self):
        self.update_button.setEnabled(False)
        self.later_button.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.status_label.setText("正在下载更新包…")

    def set_progress(self, value: int):
        self.progress_bar.setValue(value)

    def set_status(self, text: str):
        self.status_label.setText(text)

    def reset_after_failure(self, message: str):
        self.update_button.setEnabled(True)
        self.later_button.setEnabled(True)
        self.status_label.setText(message)


class UpdateController(QObject):
    """统一管理检查、下载、安装重启，供主窗口调用。"""

    def __init__(
        self,
        parent=None,
        busy_checker=None,
        before_apply=None,
    ):
        super().__init__(parent)
        self._parent_widget = parent
        self._busy_checker = busy_checker
        self._before_apply = before_apply

        self._check_worker: CheckUpdateWorker | None = None
        self._download_worker: DownloadUpdateWorker | None = None
        self._dialog: UpdateDialog | None = None

    def check_manual(self):
        self._start_check(manual=True)

    def check_silent(self):
        self._start_check(manual=False)

    def _start_check(self, manual: bool):
        if self._is_busy():
            if manual:
                QMessageBox.information(
                    self._parent_widget,
                    "提示",
                    "正在处理文件，请任务结束后再检查更新",
                )
            return

        if self._check_worker and self._check_worker.isRunning():
            return

        self._check_worker = CheckUpdateWorker(self._parent_widget)
        self._check_worker.sig_result.connect(
            lambda has_update, version, notes, asset_url, message:
                self._on_check_finished(
                    has_update,
                    version,
                    notes,
                    asset_url,
                    message,
                    manual,
                )
        )
        self._check_worker.start()

    def _is_busy(self) -> bool:
        if self._busy_checker is None:
            return False
        try:
            return bool(self._busy_checker())
        except Exception:
            return False

    def _on_check_finished(
        self,
        has_update: bool,
        latest_version: str,
        notes: str,
        asset_url: str,
        message: str,
        manual: bool,
    ):
        if not has_update:
            if manual:
                if message.startswith("检查更新失败") or message.startswith("未获取"):
                    QMessageBox.warning(self._parent_widget, "检查更新", message)
                else:
                    QMessageBox.information(
                        self._parent_widget,
                        "检查更新",
                        f"当前已是最新版本 v{APP_VERSION}",
                    )
            return

        if not asset_url:
            QMessageBox.information(
                self._parent_widget,
                "发现新版本",
                message,
            )
            return

        self._show_dialog(latest_version, notes, asset_url)

    def _show_dialog(self, latest_version: str, notes: str, asset_url: str):
        if self._dialog is not None:
            self._dialog.raise_()
            self._dialog.activateWindow()
            return

        dialog = UpdateDialog(latest_version, notes, self._parent_widget)
        self._dialog = dialog
        dialog.download_requested.connect(
            lambda: self._start_download(asset_url, dialog)
        )
        dialog.exec()
        self._dialog = None

    def _start_download(self, asset_url: str, dialog: UpdateDialog):
        dialog.set_downloading()

        self._download_worker = DownloadUpdateWorker(
            asset_url,
            self._parent_widget,
        )
        self._download_worker.sig_progress.connect(dialog.set_progress)
        self._download_worker.sig_finished.connect(
            lambda ok, path, message:
                self._on_download_finished(ok, path, message, dialog)
        )
        self._download_worker.start()

    def _on_download_finished(
        self,
        ok: bool,
        new_exe_path: str,
        message: str,
        dialog: UpdateDialog,
    ):
        if not ok:
            dialog.reset_after_failure(message)
            QMessageBox.warning(self._parent_widget, "更新失败", message)
            return

        dialog.set_status("下载完成，即将重启以完成更新…")
        QTimer.singleShot(
            800,
            lambda: self._apply_update(new_exe_path, dialog),
        )

    def _apply_update(self, new_exe_path: str, dialog: UpdateDialog):
        if self._is_busy():
            message = "正在处理文件，请任务结束后再更新"
            dialog.reset_after_failure(message)
            QMessageBox.information(self._parent_widget, "提示", message)
            return

        if self._before_apply is not None:
            try:
                self._before_apply()
            except Exception as exc:
                message = f"更新前保存配置失败：{exc}"
                dialog.reset_after_failure(message)
                QMessageBox.warning(self._parent_widget, "更新失败", message)
                return

        dialog.close()
        launch_update_and_exit(new_exe_path)
