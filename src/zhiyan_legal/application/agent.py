"""Agent Loop：多步驟自主執行 + 工具記錄 + 無進展停止 + 中斷恢復。

將 Task（含 plan）從 PENDING 推進到終態：

    PENDING → PLANNING → RUNNING →（執行各 subtask）→ REVIEWING → VERIFYING → COMPLETED
                                  ↘ 任一 subtask 失敗或超步數 → FAILED

每次工具呼叫都記錄為不可變 :class:`ToolCallRecord`，並寫入工作區 tasks/
目錄，因此中斷後可 ``resume``（重新載入同一 Task 繼續）。

「自主規劃」（自然語言 → plan）目前由 :class:`RuleBasedPlanner` 提供
（基於結構化查證目標）；完整 NLP 規劃需 LLM，屬後續（provider 驅動）。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable
from uuid import uuid4

from ..domain import (
    PermissionDecision,
    Subtask,
    Task,
    TaskStatus,
    ToolCallRecord,
    ToolCallStatus,
)
from .budget import BudgetTracker
from .permissions import SideEffect, authorize
from .task_repository import TaskRepository
from .verify_chain import verify_law


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class VerificationTarget:
    """結構化查證目標（供規則規劃器產生 plan）。"""

    law_name: str = ""
    pcode: str = ""
    article_no: str = ""


@dataclass(frozen=True)
class Tool:
    """工具規格：名稱、描述、非同步可呼叫（keyword args）＋權限/成本。"""

    name: str
    description: str
    func: Callable[..., Awaitable[dict[str, Any]]]
    required_permission: str = "read"
    side_effect: SideEffect = SideEffect.NONE
    cost: float = 0.0
    available: bool = True


def default_tools() -> dict[str, Tool]:
    """T3 預設工具集：法規查證（P0 唯一可用法律工具）。"""

    return {
        "verify_law": Tool(
            name="verify_law",
            description="查證法規條文，回傳結構化 Evidence 與閘門決策",
            func=verify_law,
            required_permission="read",
            side_effect=SideEffect.READ,
        ),
    }


class RuleBasedPlanner:
    """規則式規劃器：查證目標 → plan（每個目標一步 + 交付由 loop 收尾）。"""

    def plan(self, targets: list[VerificationTarget]) -> list[Subtask]:
        subtasks: list[Subtask] = []
        for i, target in enumerate(targets):
            label = target.law_name or target.pcode or "(未指定法規)"
            if target.article_no:
                label += f" 第 {target.article_no} 條"
            subtasks.append(
                Subtask(
                    subtask_id=f"step-{i}",
                    description=f"查證法規：{label}",
                    tool_name="verify_law",
                    tool_args={
                        "law_name": target.law_name,
                        "pcode": target.pcode,
                        "article_no": target.article_no,
                    },
                )
            )
        return subtasks


class AgentLoop:
    """執行一個已規劃的 Task，直到終態、超步數或全部子任務完成。"""

    def __init__(
        self,
        workspace_path: str,
        *,
        tools: dict[str, Tool] | None = None,
        max_steps: int = 20,
        planner=None,
        max_replans: int = 3,
        granted_permissions: set[str] | None = None,
        budget: BudgetTracker | None = None,
    ) -> None:
        self.repo = TaskRepository(workspace_path)
        self.tools = tools if tools is not None else default_tools()
        self.max_steps = max_steps
        self.planner = planner          # 可選 LLMPlanner（duck typing，避免循環 import）
        self.max_replans = max_replans
        self.granted_permissions = granted_permissions or set()
        self.budget = budget

    async def run(self, task: Task) -> Task:
        """執行任務並持續持久化；中斷後可重新載入同 task 再跑。

        若 ``task.plan`` 為空且提供 ``planner``，先以 LLM 規劃；
        若 plan 執行完仍未完成（證據不足/有阻塞）且可重規劃，則重新規劃
        （最多 ``max_replans`` 次），作為「重規劃」環節。
        """

        execution_id = uuid4().hex
        task = task.model_copy(update={"max_steps": self.max_steps})
        self.repo.save(task)

        if task.status is TaskStatus.PENDING:
            task = task.transition(TaskStatus.PLANNING)
            if not task.plan and self.planner is not None:
                plan = await self.planner.plan(task.objective, self.tools)
                task = task.model_copy(update={"plan": plan})
            self.repo.save(task)
            task = task.transition(TaskStatus.RUNNING)
            self.repo.save(task)

        replans = 0
        while not task.is_terminal:
            if task.exceeded_step_limit():
                task = task.add_blocker(
                    f"超出步數上限（{task.max_steps}）"
                ).transition(TaskStatus.FAILED)
                self.repo.save(task)
                break

            pending = self._next_pending(task)
            if pending is None:
                # plan 全部執行完，但任務仍未完成
                if self._can_replan(task, replans):
                    new_plan = await self.planner.replan(task, self.tools)
                    # 替換 plan（非追加）：歷史失敗留在 execution_history，
                    # 證據累積在 evidence_refs，不丟失審計軌跡。
                    task = task.model_copy(update={"plan": new_plan})
                    replans += 1
                    self.repo.save(task)
                    continue
                task = self._finalize(task)
                self.repo.save(task)
                break

            record = await self._execute_subtask(task, pending, execution_id)
            task = task.record_tool_call(record)
            task = self._update_subtask(task, pending.subtask_id, record)
            for ref in record.evidence_refs:
                if ref:
                    task = task.add_evidence(ref)
            self.repo.save(task)

        self.repo.save(task)
        return task

    def _can_replan(self, task: Task, replans: int) -> bool:
        """是否觸發重規劃：有 planner、未達上限、且尚未有完成證據。"""

        return (
            self.planner is not None
            and replans < self.max_replans
            and not task.can_complete()
        )

    # ── 內部 ───────────────────────────────────────────────────────────

    def _next_pending(self, task: Task) -> Subtask | None:
        for subtask in task.plan:
            if subtask.status is TaskStatus.PENDING:
                return subtask
        return None

    async def _execute_subtask(
        self, task: Task, subtask: Subtask, execution_id: str
    ) -> ToolCallRecord:
        tool_name = subtask.tool_name
        tool = self.tools.get(tool_name) if tool_name else None
        if tool is None:
            return ToolCallRecord(
                tool_call_id=uuid4().hex,
                task_id=task.task_id,
                execution_id=execution_id,
                tool_name=tool_name or "(none)",
                input_summary=subtask.description,
                status=ToolCallStatus.FAILED,
                permission_decision=PermissionDecision.DENIED,
                error=f"未知或未註冊工具：{tool_name}",
                finished_at=_now(),
            )

        # 預算檢查：耗盡則 BLOCKED，不執行、不計費。
        if self.budget is not None:
            reason = self.budget.exhausted_reason(tool.cost)
            if reason is not None:
                return ToolCallRecord(
                    tool_call_id=uuid4().hex,
                    task_id=task.task_id,
                    execution_id=execution_id,
                    tool_name=tool.name,
                    input_summary=subtask.description,
                    status=ToolCallStatus.BLOCKED,
                    permission_decision=PermissionDecision.GRANTED,
                    error=reason,
                    finished_at=_now(),
                )

        # 權限檢查：高風險未授權則 BLOCKED（稽核紀錄 permission_decision=DENIED）。
        if authorize(tool, self.granted_permissions) is PermissionDecision.DENIED:
            return ToolCallRecord(
                tool_call_id=uuid4().hex,
                task_id=task.task_id,
                execution_id=execution_id,
                tool_name=tool.name,
                input_summary=subtask.description,
                status=ToolCallStatus.BLOCKED,
                permission_decision=PermissionDecision.DENIED,
                error=f"未授權工具：{tool.name}（需要 {tool.required_permission}）",
                finished_at=_now(),
            )

        started_at = _now()
        try:
            result = await tool.func(**subtask.tool_args)
        except Exception as exc:  # 工具異常不應中斷整個 loop
            if self.budget is not None:
                self.budget.spend(tool.cost)
            return ToolCallRecord(
                tool_call_id=uuid4().hex,
                task_id=task.task_id,
                execution_id=execution_id,
                tool_name=tool.name,
                input_summary=subtask.description,
                status=ToolCallStatus.FAILED,
                permission_decision=PermissionDecision.GRANTED,
                error=f"{type(exc).__name__}: {exc}",
                started_at=started_at,
                finished_at=_now(),
            )

        if self.budget is not None:
            self.budget.spend(tool.cost)

        verified = bool(result.get("verified"))
        evidence_refs = [
            str(item.get("locator") or item.get("source_id"))
            for item in result.get("evidence", [])
            if isinstance(item, dict)
        ]
        evidence_refs = [ref for ref in evidence_refs if ref]
        decision = str(result.get("decision", ""))
        return ToolCallRecord(
            tool_call_id=uuid4().hex,
            task_id=task.task_id,
            execution_id=execution_id,
            tool_name=tool.name,
            input_summary=subtask.description,
            output_summary=f"decision={decision} evidence={len(evidence_refs)}",
            status=ToolCallStatus.SUCCESS if verified else ToolCallStatus.FAILED,
            permission_decision=PermissionDecision.GRANTED,
            evidence_refs=evidence_refs,
            started_at=started_at,
            finished_at=_now(),
        )

    def _update_subtask(
        self, task: Task, subtask_id: str, record: ToolCallRecord
    ) -> Task:
        new_plan: list[Subtask] = []
        for subtask in task.plan:
            if subtask.subtask_id == subtask_id:
                new_status = (
                    TaskStatus.COMPLETED
                    if record.status is ToolCallStatus.SUCCESS
                    else TaskStatus.FAILED
                )
                subtask = subtask.model_copy(
                    update={
                        "status": new_status,
                        "result": record.output_summary or record.error,
                    }
                )
            new_plan.append(subtask)
        return task.model_copy(update={"plan": new_plan, "updated_at": _now()})

    def _finalize(self, task: Task) -> Task:
        failed = [s for s in task.plan if s.status is TaskStatus.FAILED]
        if failed:
            return task.add_blocker(
                f"{len(failed)} 個子任務失敗"
            ).transition(TaskStatus.FAILED)
        if not task.can_complete():
            return task.add_blocker("無完成證據").transition(TaskStatus.FAILED)
        task = task.transition(TaskStatus.REVIEWING)
        task = task.transition(TaskStatus.VERIFYING)
        return task.transition(TaskStatus.COMPLETED)


__all__ = [
    "VerificationTarget",
    "Tool",
    "RuleBasedPlanner",
    "AgentLoop",
    "default_tools",
]
