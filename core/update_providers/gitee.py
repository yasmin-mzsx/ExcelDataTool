# -*- coding: utf-8 -*-
"""Gitee Release 渠道。"""

from core.update_providers.base import BaseUpdateProvider


class GiteeProvider(BaseUpdateProvider):
    name = "gitee"
    api_template = "https://gitee.com/api/v5/repos/{owner}/{repository}/releases/latest"

    def build_tag_download_url(self, raw_tag: str, filename: str) -> str:
        tag = self._quote_path_segment(raw_tag)
        name = self._quote_path_segment(filename)
        return (
            f"https://gitee.com/{self.owner}/{self.repository}"
            f"/releases/download/{tag}/{name}"
        )
