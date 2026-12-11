"""記憶系統：分層持久化記憶（L0–L4）。

分層：
- L0 安全/權限（授權、禁止事項）
- L1 偏好（模型、格式偏好）
- L2 工作區案件
- L3 任務進度
- L4 對話

不變式：
- 每條記憶有來源（source）、時間戳、範圍（scope）、版本、敏感度、授權狀態。
- ``verified`` 區分「已驗證事實」與「模型推論」：模型推論不得標 verified
  （不把模型推論當已驗證事實寫入記憶）。
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


class MemoryLevel(str, Enum):
    L0_SAFETY = "L0"       # 安全/權限
    L1_PREFERENCE = "L1"   # 偏好
    L2_CASE = "L2"         # 工作區案件
    L3_TASK = "L3"         # 任務進度
    L4_DIALOG = "L4"       # 對話


class MemorySource(str, Enum):
    SYSTEM = "system"
    USER = "user"
    TOOL = "tool"
    EVIDENCE = "evidence"
    MODEL = "model"


class Memory(BaseModel):
    """單一記憶條目（不可變）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    memory_id: str = Field(default_factory=lambda: uuid4().hex)
    level: MemoryLevel
    content: str
    source: MemorySource = MemorySource.SYSTEM
    scope: str = "workspace"                    # global / workspace / task
    version: int = 1
    sensitivity: str = "low"                    # low / medium / high / critical
    authorization_status: str = "authorized"    # authorized / pending / denied
    tags: list[str] = Field(default_factory=list)
    verified: bool = False                      # 模型推論 False；證據/系統事實 True
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


class MemoryStore:
    """工作區 ``memory/`` 目錄的分層記憶持久化（每條一檔，fail-closed）。"""

    def __init__(self, workspace_path: str | Path) -> None:
        self._dir = Path(workspace_path).expanduser().resolve() / "memory"

    def _path(self, memory_id: str) -> Path:
        return self._dir / f"{memory_id}.json"

    def add(self, memory: Memory) -> Memory:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._path(memory.memory_id).write_text(
            memory.model_dump_json(indent=2), encoding="utf-8"
        )
        return memory

    def get(self, memory_id: str) -> Memory:
        path = self._path(memory_id)
        if not path.exists():
            raise KeyError(memory_id)
        return Memory.model_validate_json(path.read_text(encoding="utf-8"))

    def list(self, level: MemoryLevel | None = None) -> list[Memory]:
        if not self._dir.exists():
            return []
        memories: list[Memory] = []
        for path in sorted(self._dir.glob("*.json")):
            try:
                memory = Memory.model_validate_json(path.read_text(encoding="utf-8"))
            except Exception:
                continue  # 損壞記憶 fail-closed
            if level is None or memory.level is level:
                memories.append(memory)
        return memories

    def update(self, memory_id: str, **changes) -> Memory:
        """更新記憶：版本 +1、更新時間戳，不變更 ``memory_id``。"""

        current = self.get(memory_id)
        updated = current.model_copy(update={
            **changes,
            "version": current.version + 1,
            "updated_at": _now(),
        })
        self._path(memory_id).write_text(
            updated.model_dump_json(indent=2), encoding="utf-8"
        )
        return updated


__all__ = [
    "MemoryLevel",
    "MemorySource",
    "Memory",
    "MemoryStore",
]
