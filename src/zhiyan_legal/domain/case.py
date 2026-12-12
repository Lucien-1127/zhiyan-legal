"""法律案件的領域契約（案件管理中心 C）。

與 ``task.py``（agent 執行任務）不同，``Case`` 是「法律案件」的領域模型：
案號、案由、類型、當事人、程序階段與狀態。遵循 domain 層慣例：不可變
（frozen）、拒絕未知欄位（extra=forbid）。
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from .case_state import CaseFactState


def _now() -> datetime:
    return datetime.now(timezone.utc)


class CaseType(str, Enum):
    """案件類型。"""

    CIVIL = "civil"
    CRIMINAL = "criminal"
    ADMINISTRATIVE = "administrative"
    FAMILY = "family"
    JUVENILE = "juvenile"
    LABOR = "labor"
    OTHER = "other"


class CaseStatus(str, Enum):
    """案件狀態。"""

    OPEN = "open"
    IN_PROGRESS = "in_progress"
    CLOSED = "closed"
    ARCHIVED = "archived"


class Case(BaseModel):
    """法律案件。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    title: str
    case_type: CaseType = CaseType.OTHER
    status: CaseStatus = CaseStatus.OPEN
    parties: list[str] = Field(default_factory=list)
    description: str = ""
    fact_state: CaseFactState = Field(default_factory=CaseFactState)
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


__all__ = ["Case", "CaseType", "CaseStatus"]
