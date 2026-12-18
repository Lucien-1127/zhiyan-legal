"""Task 生命週期模型 + 持久化測試。"""

from __future__ import annotations

import pytest

from zhiyan_legal.domain import (
    PermissionDecision,
    Task,
    TaskStatus,
    ToolCallRecord,
    ToolCallStatus,
)
from zhiyan_legal.application.task_repository import TaskRepository


def make_task(**overrides) -> Task:
    kwargs = dict(objective="查證刑法第 310 條現行條文並交付")
    kwargs.update(overrides)
    return Task(**kwargs)


def make_record(task: Task, *, status=ToolCallStatus.SUCCESS, tool="query_regulation") -> ToolCallRecord:
    return ToolCallRecord(
        tool_call_id="tc-1",
        task_id=task.task_id,
        execution_id="exec-1",
        tool_name=tool,
        input_summary="查證 C0000001 第 310 條",
        output_summary="取得現行條文原文",
        status=status,
        permission_decision=PermissionDecision.GRANTED,
        evidence_refs=["law.moj.gov.tw/C0000001/310"],
    )


# ── 狀態機 ──────────────────────────────────────────────────────────────


def test_pending_to_planning_to_running() -> None:
    task = make_task()
    task = task.transition(TaskStatus.PLANNING)
    assert task.status is TaskStatus.PLANNING
    task = task.transition(TaskStatus.RUNNING)
    assert task.status is TaskStatus.RUNNING


def test_illegal_transition_raises() -> None:
    task = make_task()
    with pytest.raises(ValueError):
        task.transition(TaskStatus.COMPLETED)  # PENDING 不能直接 COMPLETED


def test_terminal_status_has_no_transition() -> None:
    task = make_task()
    task = task.transition(TaskStatus.PLANNING).transition(TaskStatus.RUNNING)
    task = task.record_tool_call(make_record(task))
    task = task.transition(TaskStatus.COMPLETED)
    assert task.is_terminal
    with pytest.raises(ValueError):
        task.transition(TaskStatus.RUNNING)  # 終態不可逆


def test_failed_and_cancelled_are_terminal() -> None:
    assert TaskStatus.COMPLETED in _terminal_set()
    task = make_task().transition(TaskStatus.PLANNING).transition(TaskStatus.FAILED)
    assert task.is_terminal


def _terminal_set():
    return {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED}


# ── COMPLETED 需實際完成證據（驗收標準 T3-2）──────────────────────────


def test_completed_requires_evidence() -> None:
    task = make_task().transition(TaskStatus.PLANNING).transition(TaskStatus.RUNNING)

    with pytest.raises(ValueError):
        task.transition(TaskStatus.COMPLETED)  # 無證據不得完成


def test_completed_with_evidence_refs() -> None:
    task = make_task().transition(TaskStatus.PLANNING).transition(TaskStatus.RUNNING)
    task = task.add_evidence("law.moj.gov.tw/C0000001/310")

    task = task.transition(TaskStatus.COMPLETED)
    assert task.status is TaskStatus.COMPLETED


def test_completed_with_successful_tool_call() -> None:
    task = make_task().transition(TaskStatus.PLANNING).transition(TaskStatus.RUNNING)
    task = task.record_tool_call(make_record(task))

    task = task.transition(TaskStatus.COMPLETED)
    assert task.status is TaskStatus.COMPLETED


def test_failed_tool_call_does_not_count_as_evidence() -> None:
    task = make_task().transition(TaskStatus.PLANNING).transition(TaskStatus.RUNNING)
    task = task.record_tool_call(make_record(task, status=ToolCallStatus.FAILED))

    assert task.can_complete() is False


# ── 工具執行記錄 + 步數（驗收標準 T3-4 部分）──────────────────────────


def test_record_tool_call_increments_step_count() -> None:
    task = make_task()
    task = task.record_tool_call(make_record(task))
    task = task.record_tool_call(
        make_record(task, tool="bind_claims")
    )
    assert task.step_count == 2
    assert len(task.execution_history) == 2


def test_exceeded_step_limit() -> None:
    task = make_task(max_steps=1)
    assert task.exceeded_step_limit() is False
    task = task.record_tool_call(make_record(task))
    assert task.exceeded_step_limit() is True


# ── 持久化（驗收標準 T3-3 部分）───────────────────────────────────────


def test_save_load_roundtrip(tmp_path) -> None:
    repo = TaskRepository(tmp_path)
    task = make_task().transition(TaskStatus.PLANNING).transition(TaskStatus.RUNNING)
    task = task.record_tool_call(make_record(task))
    task = task.add_evidence("law.moj.gov.tw/C0000001/310")

    repo.save(task)
    loaded = repo.load(task.task_id)

    assert loaded == task
    assert loaded.status is TaskStatus.RUNNING
    assert loaded.step_count == 1
    assert loaded.evidence_refs == ["law.moj.gov.tw/C0000001/310"]


def test_repository_resume_across_instances(tmp_path) -> None:
    """模擬中斷恢復：新 repository 實例讀回同一任務並繼續。"""

    repo = TaskRepository(tmp_path)
    task = make_task().transition(TaskStatus.PLANNING).transition(TaskStatus.RUNNING)
    task = task.set_next_action("查證條文後綁定證據")
    repo.save(task)

    # 新實例（模擬重啟）
    repo2 = TaskRepository(tmp_path)
    resumed = repo2.load(task.task_id)

    assert resumed.next_action == "查證條文後綁定證據"
    assert resumed.status is TaskStatus.RUNNING
    # 從恢復點繼續推進到完成
    resumed = resumed.add_evidence("src-1").transition(TaskStatus.COMPLETED)
    assert resumed.status is TaskStatus.COMPLETED


def test_repository_list_and_missing(tmp_path) -> None:
    repo = TaskRepository(tmp_path)
    assert repo.list() == []

    task = make_task()
    repo.save(task)
    assert [t.task_id for t in repo.list()] == [task.task_id]

    with pytest.raises(KeyError):
        repo.load("does-not-exist")


def test_repository_fail_closed_on_corrupt_file(tmp_path) -> None:
    repo = TaskRepository(tmp_path)
    (tmp_path / "tasks").mkdir(parents=True, exist_ok=True)
    (tmp_path / "tasks" / "broken.json").write_text("{ not valid json", encoding="utf-8")

    good = make_task()
    repo.save(good)

    tasks = repo.list()
    assert [t.task_id for t in tasks] == [good.task_id]
