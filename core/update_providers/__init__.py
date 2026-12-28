# -*- coding: utf-8 -*-
"""更新渠道 Provider 工厂。"""

from core.update_providers.gitee import GiteeProvider
from core.update_providers.github import GitHubProvider


def create_provider(name: str, owner: str, repository: str):
    """根据渠道名创建对应的 Release Provider。"""
    if name == "github":
        return GitHubProvider(owner, repository)
    if name == "gitee":
        return GiteeProvider(owner, repository)
    raise ValueError(f"不支持的更新渠道：{name}")


__all__ = ["GiteeProvider", "GitHubProvider", "create_provider"]
