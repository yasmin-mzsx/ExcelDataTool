# -*- coding: utf-8 -*-
"""GitHub Release 渠道。"""

from core.update_providers.base import BaseUpdateProvider


class GitHubProvider(BaseUpdateProvider):
    name = "github"
    api_template = "https://api.github.com/repos/{owner}/{repository}/releases/latest"

    @property
    def headers(self) -> dict[str, str]:
        headers = super().headers
        headers["Accept"] = "application/vnd.github+json"
        return headers

    def build_tag_download_url(self, raw_tag: str, filename: str) -> str:
        tag = self._quote_path_segment(raw_tag)
        name = self._quote_path_segment(filename)
        return (
            f"https://github.com/{self.owner}/{self.repository}"
            f"/releases/download/{tag}/{name}"
        )
