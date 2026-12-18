"""Task 生命週期模型：持久化任務狀態 + 狀態機 + 工具執行記錄。

純 domain，無 I/O。與既有 :class:`ExecutionContext`（單次問答的執行快照）
區分：Task 是「跨多步自主執行」的持久狀態，可中斷恢復。

不變式：
- 狀態機轉換受限（見 ``_ALLOWED_TRANSITIONS``），非法轉換即 ``ValueError``。
- 標 ``COMPLETED`` 前必須有實際完成證據（證據引用或成功工具執行），
  無證據不得完成（驗收標準 T3-2）。
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TaskStatus(str, Enum):
    """任務狀態機。終態：COMPLETED / FAILED / CANCELLED。"""

    PENDING = "PENDING"
    PLANNING = "PLANNING"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    BLOCKED = "BLOCKED"
    REVIEWING = "REVIEWING"
    VERIFYING = "VERIFYING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


# 合法狀態轉換（終態無出邊）
_ALLOWED_TRANSITIONS: dict[TaskStatus, frozenset[TaskStatus]] = {
    TaskStatus.PENDING: frozenset({TaskStatus.PLANNING, TaskStatus.CANCELLED}),
    TaskStatus.PLANNING: frozenset(
        {TaskStatus.RUNNING, TaskStatus.FAILED, TaskStatus.CANCELLED}
    ),
    TaskStatus.RUNNING: frozenset(
        {
            TaskStatus.PAUSED,
            TaskStatus.BLOCKED,
            TaskStatus.REVIEWING,
            TaskStatus.COMPLETED,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        }
    ),
    TaskStatus.PAUSED: frozenset(
        {TaskStatus.RUNNING, TaskStatus.FAILED, TaskStatus.CANCELLED}
    ),
    TaskStatus.BLOCKED: frozenset(
        {TaskStatus.RUNNING, TaskStatus.FAILED, TaskStatus.CANCELLED}
    ),
    TaskStatus.REVIEWING: frozenset(
        {TaskStatus.VERIFYING, TaskStatus.RUNNING, TaskStatus.FAILED}
    ),
    TaskStatus.VERIFYING: frozenset(
        {TaskStatus.COMPLETED, TaskStatus.RUNNING, TaskStatus.FAILED}
    ),
    TaskStatus.COMPLETED: frozenset(),
    TaskStatus.FAILED: frozenset(),
    TaskStatus.CANCELLED: frozenset(),
}

# 終態集合
_TERMINAL = frozenset(
    {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED}
)


class ToolCallStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"


class PermissionDecision(str, Enum):
    GRANTED = "GRANTED"
    DENIED = "DENIED"


class Subtask(BaseModel):
    """計畫中的單一子任務（可對應一次工具呼叫）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    subtask_id: str
    description: str
    tool_name: str | None = None          # 執行此 subtask 的工具；None＝純交付/檢查步
    tool_args: dict[str, Any] = Field(default_factory=dict)
    status: TaskStatus = TaskStatus.PENDING
    result: str | None = None


class ToolCallRecord(BaseModel):
    """一次工具呼叫的不可變記錄（audit trail）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    tool_call_id: str
    task_id: str
    execution_id: str
    tool_name: str
    input_summary: str                      # 輸入摘要（不含機敏）
    output_summary: str = ""
    status: ToolCallStatus = ToolCallStatus.SUCCESS
    permission_decision: PermissionDecision = PermissionDecision.GRANTED
    evidence_refs: list[str] = Field(default_factory=list)
    error: str | None = None
    started_at: datetime = Field(default_factory=_now)
    finished_at: datetime | None = None


class Task(BaseModel):
    """跨多步自主執行的持久任務狀態。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    task_id: str = Field(default_factory=lambda: uuid4().hex)
    objective: str
    deliverables: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    plan: list[Subtask] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    execution_history: list[ToolCallRecord] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    next_action: str | None = None
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)
    max_steps: int = 20
    step_count: int = 0

    # ── 狀態機 ────────────────────────────────────────────────────────

    @property
    def is_terminal(self) -> bool:
        return self.status in _TERMINAL

    def can_complete(self) -> bool:
        """COMPLETED 前必須有實際完成證據（證據引用或成功工具執行）。"""

        return bool(self.evidence_refs) or any(
            record.status is ToolCallStatus.SUCCESS
            for record in self.execution_history
        )

    def transition(self, new_status: TaskStatus) -> "Task":
        """轉換狀態；非法轉換或無證據完成時 ``ValueError``。"""

        allowed = _ALLOWED_TRANSITIONS.get(self.status, frozenset())
        if new_status not in allowed:
            raise ValueError(f"非法狀態轉換：{self.status.value} → {new_status.value}")
        if new_status is TaskStatus.COMPLETED and not self.can_complete():
            raise ValueError("COMPLETED 需要實際完成證據，不得無證據完成")
        return self.model_copy(
            update={"status": new_status, "updated_at": _now()}
        )

    # ── 不可變更新（model_copy）───────────────────────────────────────

    def record_tool_call(self, record: ToolCallRecord) -> "Task":
        """追加一次工具執行記錄，並遞增步數計數。"""

        return self.model_copy(
            update={
                "execution_history": [*self.execution_history, record],
                "step_count": self.step_count + 1,
                "updated_at": _now(),
            }
        )

    def add_evidence(self, ref: str) -> "Task":
        """追加一條證據定位（來源識別，可稽核）。"""

        if not ref.strip():
            raise ValueError("證據引用不可為空")
        return self.model_copy(
            update={"evidence_refs": [*self.evidence_refs, ref], "updated_at": _now()}
        )

    def add_blocker(self, blocker: str) -> "Task":
        """追加一個阻塞原因。"""

        if not blocker.strip():
            raise ValueError("阻塞原因不可為空")
        return self.model_copy(
            update={"blockers": [*self.blockers, blocker], "updated_at": _now()}
        )

    def set_next_action(self, action: str | None) -> "Task":
        """設定下一步動作提示（供 resume 恢復）。"""

        return self.model_copy(update={"next_action": action, "updated_at": _now()})

    def exceeded_step_limit(self) -> bool:
        return self.step_count >= self.max_steps


__all__ = [
    "TaskStatus",
    "ToolCallStatus",
    "PermissionDecision",
    "Subtask",
    "ToolCallRecord",
    "Task",
]
