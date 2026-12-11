"""十大功能域中心（A–J）的組織抽象與註冊表（Stage 2）。

此套件只新增「中心」組織層，不改變底層模組（domain / pipeline /
providers / tools …）的既有 API。
"""

from __future__ import annotations

from .base import Capability, Center, CenterStatus
from .registry import CenterRegistry
from .builtin import (
    LawResearchCenter,
    JudgmentResearchCenter,
    CaseManagementCenter,
    DocumentWorkCenter,
    RegulationMonitorCenter,
    ResearchEngineCenter,
    KnowledgeManagementCenter,
    SystemAdminCenter,
    WebFrontendCenter,
    MobileCenter,
    build_default_centers,
)

__all__ = [
    "Capability",
    "CenterStatus",
    "Center",
    "CenterRegistry",
    "LawResearchCenter",
    "JudgmentResearchCenter",
    "CaseManagementCenter",
    "DocumentWorkCenter",
    "RegulationMonitorCenter",
    "ResearchEngineCenter",
    "KnowledgeManagementCenter",
    "SystemAdminCenter",
    "WebFrontendCenter",
    "MobileCenter",
    "build_default_centers",
]
