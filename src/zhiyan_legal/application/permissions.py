"""工具權限檢查 + 高風險阻擋 + 機敏遮蔽（T5）。"""

from __future__ import annotations

import re
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from ..domain import PermissionDecision


class SideEffect(str, Enum):
    """工具副作用等級（由低到高）。"""

    NONE = "none"              # 無副作用
    READ = "read"              # 讀取（含本地查證）
    WRITE = "write"            # 寫入工作區
    EXTERNAL = "external"      # 對外提交／寫外部
    TRANSACTION = "transaction"  # 交易
    NOTIFY = "notify"          # 通知


# 高風險副作用：需明確授權，未授權即阻擋。
HIGH_RISK: frozenset[SideEffect] = frozenset(
    {SideEffect.WRITE, SideEffect.EXTERNAL, SideEffect.TRANSACTION, SideEffect.NOTIFY}
)


class ToolSpec(BaseModel):
    """工具規格：名稱/描述/schema/所需權限/副作用/逾時/成本/可用狀態。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    description: str
    required_permission: str = "read"       # 所需權限
    side_effect: SideEffect = SideEffect.NONE
    timeout_seconds: float = 60.0
    cost: float = 0.0                        # 每次呼叫成本（免費額度）
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    available: bool = True


def is_high_risk(spec: ToolSpec) -> bool:
    return spec.side_effect in HIGH_RISK


def authorize(spec: ToolSpec, granted_permissions: set[str]) -> PermissionDecision:
    """授權檢查：高風險工具的所需權限未授予時阻擋（fail-closed）。"""

    if not spec.available:
        return PermissionDecision.DENIED
    if spec.side_effect in HIGH_RISK and spec.required_permission not in granted_permissions:
        return PermissionDecision.DENIED
    return PermissionDecision.GRANTED


# ── 機敏遮蔽 ────────────────────────────────────────────────────────────

_API_KEY = re.compile(r"\b(sk-[A-Za-z0-9_\-]{6,})\b")
_EMAIL = re.compile(r"\b([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
_PHONE = re.compile(r"\b(09\d{2})[- ]?(\d{3})[- ]?(\d{3})\b")
_ID_CARD = re.compile(r"\b([A-Z]\d{9})\b")


def redact(text: str) -> str:
    """遮蔽機敏資料：API key、email、電話、身分證號。"""

    if not text:
        return text
    result = text
    result = _API_KEY.sub(_mask_key, result)
    result = _EMAIL.sub(_mask_email, result)
    result = _PHONE.sub(r"\1-***-***", result)
    result = _ID_CARD.sub(_mask_id, result)
    return result


def _mask_key(match: "re.Match[str]") -> str:
    value = match.group(1)
    return value[:4] + "*" * max(len(value) - 8, 1) + value[-4:]


def _mask_email(match: "re.Match[str]") -> str:
    value = match.group(1)
    local, _, domain = value.partition("@")
    return f"{local[:2]}***@{domain}"


def _mask_id(match: "re.Match[str]") -> str:
    value = match.group(1)
    return value[0] + "*" * (len(value) - 4) + value[-3:]


__all__ = [
    "SideEffect",
    "HIGH_RISK",
    "ToolSpec",
    "is_high_risk",
    "authorize",
    "redact",
]
