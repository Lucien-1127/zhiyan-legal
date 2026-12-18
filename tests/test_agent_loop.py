"""Agent Loop 測試：多步驟執行、記錄、停止、恢復（對應 T3 驗收標準）。"""

from __future__ import annotations

import asyncio

from zhiyan_legal.domain import Subtask, Task, TaskStatus, ToolCallStatus
from zhiyan_legal.application.agent import (
    AgentLoop,
    RuleBasedPlanner,
    Tool,
    VerificationTarget,
)


def _run(coro):
    return asyncio.run(coro)


def _fake_verify(evidence_id: str):
    async def _fn(**kwargs):
        return {
            "verified": True,
            "decision": "DELIVER",
            "evidence": [{"source_id": evidence_id}],
        }
    return _fn


def make_targets(n=2):
    return [
        VerificationTarget(pcode="C0000001", article_no=str(a)) for a in range(310, 310 + n)
    ]


# ── 驗收標準 1：多步驟 → 查證 → 交付（mock 工具，驗 loop 結構）──────────


def test_loop_multi_step_with_mock_tools(tmp_path):
    plan = RuleBasedPlanner().plan(make_targets(2))
    task = Task(objective="查證刑法第 310 條與第 311 條", plan=plan)
    tools = {
        "verify_law": Tool("verify_law", "fake", _fake_verify("src-1")),
    }
    loop = AgentLoop(str(tmp_path), tools=tools)

    result = _run(loop.run(task))

    assert result.status is TaskStatus.COMPLETED
    assert result.step_count == 2
    assert len(result.execution_history) == 2
    assert all(r.status is ToolCallStatus.SUCCESS for r in result.execution_history)
    assert len(result.evidence_refs) == 2


def test_loop_records_tool_calls_with_evidence(tmp_path):
    plan = RuleBasedPlanner().plan([VerificationTarget(pcode="C0000001", article_no="310")])
    task = Task(objective="查證刑法第 310 條", plan=plan)
    loop = AgentLoop(str(tmp_path), tools={"verify_law": Tool("verify_law", "fake", _fake_verify("src-310"))})

    result = _run(loop.run(task))

    record = result.execution_history[0]
    assert record.tool_name == "verify_law"
    assert record.task_id == task.task_id
    assert record.status is ToolCallStatus.SUCCESS
    assert record.evidence_refs == ["src-310"]


# ── 驗收標準 1（integration）：真實法規查證鏈 ──────────────────────────


def test_loop_real_verification_integration(tmp_path):
    plan = RuleBasedPlanner().plan([VerificationTarget(pcode="C0000001", article_no="310")])
    task = Task(objective="查證刑法第 310 條現行條文", plan=plan)
    loop = AgentLoop(str(tmp_path))  # 用真實 verify_law

    result = _run(loop.run(task))

    assert result.status is TaskStatus.COMPLETED
    assert result.evidence_refs, "應累積真實證據引用"
    assert result.execution_history[0].status is ToolCallStatus.SUCCESS


# ── 驗收標準 2：無完成證據不得 COMPLETED ────────────────────────────────


def test_loop_fails_when_no_evidence(tmp_path):
    async def _no_evidence(**kwargs):
        return {"verified": False, "decision": "STOP", "evidence": []}

    plan = RuleBasedPlanner().plan([VerificationTarget(pcode="C0000001", article_no="99999")])
    task = Task(objective="查證不存在條文", plan=plan)
    loop = AgentLoop(str(tmp_path), tools={"verify_law": Tool("verify_law", "fake", _no_evidence)})

    result = _run(loop.run(task))

    assert result.status is TaskStatus.FAILED
    assert not result.can_complete()


# ── 驗收標準 3：中斷恢復 ────────────────────────────────────────────────


def test_resume_continues_from_pending_subtask(tmp_path):
    plan = RuleBasedPlanner().plan(make_targets(2))
    task = Task(objective="查證兩條法規", plan=plan)
    loop = AgentLoop(str(tmp_path), tools={"verify_law": Tool("verify_law", "fake", _fake_verify("src-x"))})

    # 首次執行完整跑完（建立持久化任務）
    first = _run(loop.run(task))
    assert first.status is TaskStatus.COMPLETED
    assert loop.repo.exists(task.task_id)

    # 模擬重啟：新 AgentLoop 實例載入同一任務
    loop2 = AgentLoop(str(tmp_path), tools={"verify_law": Tool("verify_law", "fake", _fake_verify("src-y"))})
    resumed = loop2.repo.load(task.task_id)
    assert resumed.status is TaskStatus.COMPLETED

    # 從 RUNNING 且第一步完成的中間態 resume（模擬執行到一半中斷）
    mid = Task(
        task_id="mid-task",
        objective="查證兩條法規",
        plan=RuleBasedPlanner().plan(make_targets(2)),
    ).transition(TaskStatus.PLANNING).transition(TaskStatus.RUNNING)
    # 手動標記第一步完成
    mid = mid.model_copy(update={"plan": [
        mid.plan[0].model_copy(update={"status": TaskStatus.COMPLETED}),
        mid.plan[1],
    ]})
    loop2.repo.save(mid)

    resumed_mid = _run(loop2.run(mid))
    assert resumed_mid.status is TaskStatus.COMPLETED
    # 只執行剩餘的 1 步（第一步已完成）
    assert resumed_mid.step_count == 1


# ── 驗收標準 4：超步數自動停止 ──────────────────────────────────────────


def test_stop_on_step_limit(tmp_path):
    plan = RuleBasedPlanner().plan(make_targets(2))
    task = Task(objective="查證兩條法規", plan=plan)
    loop = AgentLoop(str(tmp_path), tools={"verify_law": Tool("verify_law", "fake", _fake_verify("src-z"))}, max_steps=1)

    result = _run(loop.run(task))

    assert result.status is TaskStatus.FAILED
    assert any("步數上限" in b for b in result.blockers)


# ── 未註冊工具 fail-closed ──────────────────────────────────────────────


def test_unknown_tool_fails_closed(tmp_path):
    task = Task(
        objective="x",
        plan=[Subtask(subtask_id="s0", description="查未知工具", tool_name="nonexistent")],
    )
    loop = AgentLoop(str(tmp_path))

    result = _run(loop.run(task))

    assert result.status is TaskStatus.FAILED
    assert result.execution_history[0].status is ToolCallStatus.FAILED
