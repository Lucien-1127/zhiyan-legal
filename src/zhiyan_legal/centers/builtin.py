"""十大功能域中心（A–J）與預設註冊工廠。

每個中心的能力宣告都對應到現有程式碼或明確標記為 planned。已實作的
能力其 entrypoint 皆為真實的 CLI 命令、API 端點或模組路徑；尚未實作的
中心（案件管理中心）其能力一律標記 ``kind="planned"``，不假裝可用。
"""

from __future__ import annotations

from .base import Capability, Center, CenterStatus
from .registry import CenterRegistry


class LawResearchCenter(Center):
    """A. 法律研究中心 — 端到端法律分析與查證。"""

    key = "law-research"
    name = "法律研究中心"

    def capabilities(self) -> list[Capability]:
        return [
            Capability(
                "legal-qa",
                "cli",
                "端到端法律分析（內建查證閘門）",
                "zhiyan-legal",
            ),
            Capability(
                "verify-law",
                "cli",
                "法規查證鏈（查證→驗證→綁定→閘門）",
                "zhiyan-legal --verify-law",
            ),
            Capability(
                "chat-api",
                "api",
                "法律對話 API",
                "POST /api/chat",
            ),
            Capability(
                "application-engine",
                "module",
                "應用協調器",
                "zhiyan_legal.application.engine",
            ),
        ]

    def dependencies(self) -> set[str]:
        return {"research-engine"}


class JudgmentResearchCenter(Center):
    """B. 裁判書研究中心 — 判決檢索與原文引用。"""

    key = "judgment-research"
    name = "裁判書研究中心"

    def capabilities(self) -> list[Capability]:
        return [
            Capability(
                "judgment-search",
                "cli",
                "判決 RAG 檢索",
                "zhiyan-judgment-rag search",
            ),
            Capability(
                "judgment-api",
                "api",
                "判決檢索 API",
                "POST /api/judgments/search",
            ),
            Capability(
                "judgment-rag",
                "module",
                "判決向量檢索",
                "zhiyan_legal.judgment_rag",
            ),
        ]

    def dependencies(self) -> set[str]:
        return {"research-engine"}


class CaseManagementCenter(Center):
    """C. 案件管理中心 — 核心模型與倉儲已實作，受理/追蹤流程仍規劃中。"""

    key = "case-management"
    name = "案件管理中心"

    def capabilities(self) -> list[Capability]:
        return [
            Capability(
                "case-model",
                "module",
                "法律案件領域模型",
                "zhiyan_legal.domain.case",
            ),
            Capability(
                "case-repository",
                "module",
                "案件 CRUD 倉儲",
                "zhiyan_legal.application.case_repository",
            ),
            Capability("case-intake", "planned", "案件受理與登錄流程", ""),
            Capability("case-tracking", "planned", "案件進度追蹤流程", ""),
            Capability("case-docket", "planned", "案件卷宗管理", ""),
        ]

    def status(self) -> CenterStatus:
        return CenterStatus(
            key=self.key,
            name=self.name,
            ready=True,
            detail="核心模型與倉儲已實作；受理/追蹤流程規劃中",
        )


class DocumentWorkCenter(Center):
    """D. 法律文件工作中心 — 書狀與合約產生。"""

    key = "document-work"
    name = "法律文件工作中心"

    def capabilities(self) -> list[Capability]:
        return [
            Capability(
                "doc-generator",
                "module",
                "書狀/文件產生器",
                "zhiyan_legal.doc_generator",
            ),
            Capability(
                "nda-gen",
                "cli",
                "合約產生（排版校驗）",
                "scripts/gen_nda_pro.py",
            ),
        ]


class RegulationMonitorCenter(Center):
    """E. 法規監控中心 — 法規異動追蹤與比對。"""

    key = "regulation-monitor"
    name = "法規監控中心"

    def capabilities(self) -> list[Capability]:
        return [
            Capability(
                "regulation-tracker",
                "module",
                "法規異動追蹤",
                "zhiyan_legal.regulation_tracker",
            ),
            Capability(
                "regulation-diff",
                "module",
                "法規差異比對",
                "zhiyan_legal.regulation_diff",
            ),
            Capability(
                "regulation-check",
                "cli",
                "法規版本比對",
                "scripts/regulation_check.py",
            ),
        ]


class ResearchEngineCenter(Center):
    """F. AI 研究引擎 — 模型提供者與閘門管線。"""

    key = "research-engine"
    name = "AI 研究引擎"

    def capabilities(self) -> list[Capability]:
        return [
            Capability(
                "engine",
                "module",
                "AI 引擎 facade",
                "zhiyan_legal.engine",
            ),
            Capability(
                "agent-loop",
                "module",
                "多步驟 Agent 迴圈",
                "zhiyan_legal.application.agent",
            ),
            Capability(
                "planner",
                "module",
                "LLM 規劃與重規劃",
                "zhiyan_legal.application.planner",
            ),
            Capability(
                "providers",
                "module",
                "模型提供者鏈（含 Ollama／自訂 endpoint）",
                "zhiyan_legal.providers",
            ),
            Capability(
                "pipeline",
                "module",
                "九閘門管線",
                "zhiyan_legal.pipeline",
            ),
        ]


class KnowledgeManagementCenter(Center):
    """G. 知識管理中心 — 知識圖譜與向量檢索。"""

    key = "knowledge-management"
    name = "知識管理中心"

    def capabilities(self) -> list[Capability]:
        return [
            Capability(
                "graphrag",
                "module",
                "知識圖譜 + 向量檢索",
                "zhiyan_legal.graphrag",
            ),
            Capability(
                "memory",
                "module",
                "對話記憶",
                "zhiyan_legal.application.memory",
            ),
            Capability(
                "compaction",
                "module",
                "記憶壓縮",
                "zhiyan_legal.application.compaction",
            ),
            Capability(
                "knowledge-graph",
                "module",
                "民法債編知識圖譜",
                "data/knowledge_graph/civil_code.json",
            ),
        ]


class SystemAdminCenter(Center):
    """H. 系統管理中心 — 狀態查詢、文件重載與中心登錄。"""

    key = "system-admin"
    name = "系統管理中心"

    def capabilities(self) -> list[Capability]:
        return [
            Capability(
                "status-api",
                "api",
                "系統狀態查詢",
                "GET /api/status",
            ),
            Capability(
                "reload-api",
                "api",
                "重新載入文件",
                "POST /api/reload",
            ),
            Capability(
                "workspace",
                "cli",
                "工作區管理",
                "zhiyan workspace",
            ),
            Capability(
                "auth",
                "cli",
                "憑證管理（BYOK）",
                "zhiyan auth",
            ),
            Capability(
                "agent-cli",
                "cli",
                "互動式 Agent",
                "zhiyan agent",
            ),
            Capability(
                "center-registry",
                "module",
                "中心註冊表",
                "zhiyan_legal.centers",
            ),
        ]


class WebFrontendCenter(Center):
    """I. Web 前端及 UX/UI — 靜態單頁前端。"""

    key = "web-frontend"
    name = "Web 前端及 UX/UI"

    def capabilities(self) -> list[Capability]:
        return [
            Capability(
                "spa",
                "web",
                "單頁前端",
                "frontend/index.html",
            ),
        ]


class MobileCenter(Center):
    """J. Flutter 手機端 — 法規監控 App。"""

    key = "mobile"
    name = "Flutter 手機端"

    def capabilities(self) -> list[Capability]:
        return [
            Capability(
                "flutter-app",
                "mobile",
                "法規監控 App",
                "law_monitor_app/",
            ),
        ]

    def status(self) -> CenterStatus:
        return CenterStatus(
            key=self.key,
            name=self.name,
            ready=True,
            detail="程式碼結構完整，但未本機編譯驗證（需 Flutter SDK）",
        )


_CENTERS: list[type[Center]] = [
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
]


def build_default_centers() -> CenterRegistry:
    """建立含十大中心（A–J）的預設註冊表。"""
    registry = CenterRegistry()
    for center_cls in _CENTERS:
        registry.register(center_cls())
    return registry


__all__ = [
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
