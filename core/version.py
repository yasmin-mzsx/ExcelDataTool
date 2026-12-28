# -*- coding: utf-8 -*-
"""
版本号、更新渠道和发布产物命名。

配置文件：config/app_channel.json
- channel：当前更新渠道，github 或 gitee。
- version：当前版本号，纯数字点分段，不带 v 前缀。
- channels：各渠道的 owner/repository；缺失时使用本文件内置默认值。

源码运行和 PyInstaller 打包后都优先读取外部 config/app_channel.json。
"""

import json
import re
import sys
from pathlib import Path

DEFAULT_VERSION = "1.1"
DEFAULT_CHANNEL = "github"
PLATFORM_TAG = "windows_x64"

DEFAULT_CHANNELS = {
    "github": {
        "owner": "yasmin-mzsx",
        "repository": "ExcelDataTool",
    },
    "gitee": {
        "owner": "zylvin",
        "repository": "ExcelDataTool",
    },
}

_CONFIG_DIR = "config"
_CONFIG_CHANNEL_FILE = "app_channel.json"


def _config_candidates() -> list[Path]:
    """返回配置文件候选路径，外部 exe 同级配置优先于打包内置配置。"""
    candidates: list[Path] = []

    if getattr(sys, "frozen", False):
        candidates.append(
            Path(sys.executable).resolve().parent / _CONFIG_DIR / _CONFIG_CHANNEL_FILE
        )

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / _CONFIG_DIR / _CONFIG_CHANNEL_FILE)

    candidates.append(
        Path(__file__).resolve().parents[1] / _CONFIG_DIR / _CONFIG_CHANNEL_FILE
    )
    return candidates


def _load_config() -> dict:
    """读取第一个存在且格式正确的渠道配置文件。"""
    for path in _config_candidates():
        try:
            if path.exists():
                with path.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            continue
    return {}


def get_app_version() -> str:
    """返回当前版本号；配置缺失或非法时使用默认版本。"""
    version = str(_load_config().get("version", "")).strip()
    return version or DEFAULT_VERSION


def get_channel_name(channel: str | None = None) -> str:
    """返回合法渠道名，非法值回落到默认渠道。"""
    data = _load_config()
    name = channel if channel is not None else data.get("channel", DEFAULT_CHANNEL)
    name = str(name).strip().lower()
    return name if name in DEFAULT_CHANNELS else DEFAULT_CHANNEL


def get_channel() -> str:
    """兼容打包配置（ExcelDataTool.spec）的旧函数名，等价于 get_channel_name。"""
    return get_channel_name()


def get_channel_config(channel: str | None = None) -> dict:
    """返回指定渠道的 owner、repository 和渠道名，并合并外部 JSON 覆盖项。"""
    data = _load_config()
    name = get_channel_name(channel)
    config = dict(DEFAULT_CHANNELS[name])

    channels = data.get("channels")
    if isinstance(channels, dict):
        user_config = channels.get(name)
        if isinstance(user_config, dict):
            owner = user_config.get("owner")
            if isinstance(owner, str) and owner.strip():
                config["owner"] = owner.strip()

            repository = user_config.get("repository", user_config.get("repo"))
            if isinstance(repository, str) and repository.strip():
                config["repository"] = repository.strip()

    config["name"] = name
    return config


def normalize_version(tag: str) -> str:
    """去掉版本 Tag 开头的 v/V。"""
    return re.sub(r"^[vV]", "", str(tag).strip())


def version_tuple(version: str) -> tuple[int, int, int]:
    """把版本号转换为可比较的三段整数元组。"""
    parts = []
    for segment in str(version).split(".")[:3]:
        match = re.search(r"\d+", segment)
        parts.append(int(match.group()) if match else 0)

    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


APP_VERSION = get_app_version()


def is_newer(latest_tag: str, current: str | None = None) -> bool:
    """判断线上版本是否比当前版本新；无法解析时按无新版处理。"""
    try:
        current_version = APP_VERSION if current is None else current
        return version_tuple(normalize_version(latest_tag)) > version_tuple(current_version)
    except Exception:
        return False


def exe_name(version: str = APP_VERSION) -> str:
    """返回不含 .exe 后缀的发布产物文件名。"""
    return f"ExcelDataTool_v{version}_{PLATFORM_TAG}"


def release_tag(version: str = APP_VERSION) -> str:
    """返回带 v 前缀的 Release Tag。"""
    return f"v{version}"
