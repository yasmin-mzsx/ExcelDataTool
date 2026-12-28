# -*- coding: utf-8 -*-
"""Release 渠道公共解析逻辑。"""

from urllib.parse import quote

from core.version import PLATFORM_TAG, exe_name, is_newer, normalize_version


class BaseUpdateProvider:
    name = ""
    api_template = ""

    def __init__(self, owner: str, repository: str):
        self.owner = owner
        self.repository = repository

    @property
    def release_api_url(self) -> str:
        return self.api_template.format(
            owner=self.owner,
            repo=self.repository,
            repository=self.repository,
        )

    @property
    def headers(self) -> dict[str, str]:
        return {"User-Agent": "ExcelDataTool-updater/1.0"}

    def build_request(self, url: str):
        import urllib.request

        return urllib.request.Request(url, headers=self.headers)

    def parse_release(self, payload: dict, current_version: str | None = None) -> dict:
        """把渠道 Release JSON 统一成更新线程使用的结果结构。"""
        raw_tag = str(payload.get("tag_name", "") or "").strip()
        if not raw_tag:
            raise ValueError("未获取到版本信息")

        latest_version = normalize_version(raw_tag)
        notes = payload.get("body", "") or payload.get("description", "") or ""

        if not is_newer(latest_version, current_version):
            return {
                "has_update": False,
                "latest_version": latest_version,
                "notes": str(notes),
                "asset_url": "",
                "message": "当前已是最新版本",
            }

        asset_url = self.find_asset_url(payload, latest_version, raw_tag)
        if not asset_url:
            return {
                "has_update": True,
                "latest_version": latest_version,
                "notes": str(notes),
                "asset_url": "",
                "message": f"发现新版本 {raw_tag}，但暂未上传 {PLATFORM_TAG} 更新包",
            }

        return {
            "has_update": True,
            "latest_version": latest_version,
            "notes": str(notes),
            "asset_url": asset_url,
            "message": "发现新版本",
        }

    def find_asset_url(self, payload: dict, version: str, raw_tag: str) -> str:
        """按固定 EXE 命名规则查找下载地址。"""
        wanted_name = f"{exe_name(version)}.exe"

        for asset in self._iter_assets(payload):
            name = self._asset_name(asset)
            if name != wanted_name or PLATFORM_TAG not in name:
                continue

            url = self._asset_url(asset)
            if url:
                return url

            fallback = self.build_tag_download_url(raw_tag, name)
            if fallback:
                return fallback

        return ""

    def build_tag_download_url(self, raw_tag: str, filename: str) -> str:
        """部分渠道未返回附件直链时，按平台固定下载路由拼接。"""
        return ""

    @staticmethod
    def _iter_assets(payload: dict):
        for key in ("assets", "attach_files", "attachFiles"):
            items = payload.get(key)
            if isinstance(items, list):
                for item in items:
                    yield item

    @staticmethod
    def _asset_name(asset) -> str:
        if isinstance(asset, dict):
            return str(
                asset.get("name")
                or asset.get("file_name")
                or asset.get("filename")
                or ""
            )
        return str(asset)

    @staticmethod
    def _asset_url(asset) -> str:
        if not isinstance(asset, dict):
            return ""

        for key in (
            "browser_download_url",
            "download_url",
            "downloadUrl",
            "url",
            "href",
        ):
            value = asset.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return ""

    @staticmethod
    def _quote_path_segment(value: str) -> str:
        return quote(str(value), safe="")
