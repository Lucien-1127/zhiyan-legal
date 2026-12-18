"""權限 + 成本控制測試（對應 T5 驗收標準）。"""

from __future__ import annotations

import asyncio

from zhiyan_legal.domain import (
    PermissionDecision,
    Subtask,
    Task,
    TaskStatus,
    ToolCallStatus,
)
from zhiyan_legal.application.agent import AgentLoop, Tool
from zhiyan_legal.application.permissions import (
    HIGH_RISK,
    SideEffect,
    ToolSpec,
    authorize,
    is_high_risk,
    redact,
)
from zhiyan_legal.application.budget import Budget, BudgetTracker


# ── 驗收標準 1：超費用/步數/時間預算自動停止 ───────────────────────────


def test_budget_stops_on_cost():
    tracker = BudgetTracker(Budget(max_cost=1.0))
    assert tracker.can_proceed(0.5)
    tracker.spend(0.5)
    assert tracker.can_proceed(0.6) is False  # 0.5 + 0.6 > 1.0
    assert "成本預算" in tracker.exhausted_reason(0.6)


def test_budget_stops_on_steps():
    tracker = BudgetTracker(Budget(max_steps=2))
    assert tracker.can_proceed()
    tracker.spend()
    tracker.spend()
    assert tracker.can_proceed() is False
    assert "步數預算" in tracker.exhausted_reason()


def test_budget_stops_on_time():
    fake_now = [0.0]

    def clock():
        return fake_now[0]

    tracker = BudgetTracker(Budget(max_time_seconds=10.0), clock=clock)
    assert tracker.can_proceed()
    fake_now[0] = 11.0
    assert tracker.can_proceed() is False
    assert "時間預算" in tracker.exhausted_reason()


# ── 驗收標準 2：未授權外部寫入/交易被阻擋 ──────────────────────────────


def test_high_risk_tool_requires_permission():
    external = ToolSpec(
        name="submit_document",
        description="對外提交法律文件",
        required_permission="external",
        side_effect=SideEffect.EXTERNAL,
    )
    assert is_high_risk(external)
    # 未授權 → DENIED
    assert authorize(external, granted_permissions=set()) is PermissionDecision.DENIED
    # 授權 → GRANTED
    assert authorize(external, granted_permissions={"external"}) is PermissionDecision.GRANTED


def test_transaction_requires_permission():
    transaction = ToolSpec(
        name="pay_fee",
        description="支付",
        required_permission="transaction",
        side_effect=SideEffect.TRANSACTION,
    )
    assert authorize(transaction, granted_permissions={"read", "write"}) is PermissionDecision.DENIED
    assert authorize(transaction, granted_permissions={"transaction"}) is PermissionDecision.GRANTED


def test_low_risk_tool_allowed_by_default():
    read = ToolSpec(
        name="verify_law",
        description="查證法規",
        required_permission="read",
        side_effect=SideEffect.READ,
    )
    assert not is_high_risk(read)
    assert authorize(read, granted_permissions=set()) is PermissionDecision.GRANTED


def test_unavailable_tool_denied():
    spec = ToolSpec(name="offline", description="已下線", available=False)
    assert authorize(spec, granted_permissions={"read"}) is PermissionDecision.DENIED


def test_high_risk_set_contains_external_write_transaction_notify():
    assert HIGH_RISK == {
        SideEffect.WRITE,
        SideEffect.EXTERNAL,
        SideEffect.TRANSACTION,
        SideEffect.NOTIFY,
    }


# ── 驗收標準 3：機敏資料遮蔽 ───────────────────────────────────────────


def test_redact_api_key():
    text = "用這個 key：sk-abcdefgh12345678 查證"
    redacted = redact(text)
    assert "sk-abcdefgh12345678" not in redacted
    assert "sk-a" in redacted


def test_redact_email():
    text = "聯絡 l62665348@proton.me 回報"
    redacted = redact(text)
    assert "l62665348@proton.me" not in redacted
    assert "@proton.me" in redacted


def test_redact_phone():
    redacted = redact("電話 0912345678")
    assert "0912345678" not in redacted


def test_redact_id_card():
    redacted = redact("身分證 A123456789")
    assert "A123456789" not in redacted


def test_redact_preserves_non_sensitive():
    text = "查證刑法第 310 條現行條文"
    assert redact(text) == text


def test_redact_empty():
    assert redact("") == ""


# ── 整合：權限 + 預算在 AgentLoop 執行時生效 ───────────────────────────


def test_agent_loop_blocks_unauthorized_tool(tmp_path):
    async def _submit(**kwargs):
        return {"verified": True, "decision": "DELIVER", "evidence": []}

    tools = {
        "submit_document": Tool(
            name="submit_document",
            description="對外提交法律文件",
            func=_submit,
            required_permission="external",
            side_effect=SideEffect.EXTERNAL,
        )
    }
    plan = [Subtask(subtask_id="s0", description="提交文件", tool_name="submit_document")]
    task = Task(objective="提交文件", plan=plan)
    loop = AgentLoop(str(tmp_path), tools=tools, granted_permissions=set())  # 未授權

    result = asyncio.run(loop.run(task))

    assert result.status is TaskStatus.FAILED
    record = result.execution_history[0]
    assert record.status is ToolCallStatus.BLOCKED
    assert record.permission_decision is PermissionDecision.DENIED


def test_agent_loop_stops_on_budget(tmp_path):
    async def _verify(**kwargs):
        return {"verified": True, "decision": "DELIVER", "evidence": [{"locator": "loc"}]}

    tools = {"verify_law": Tool("verify_law", "查證", _verify, cost=1.0)}
    plan = [Subtask(subtask_id="s0", description="查證", tool_name="verify_law")]
    task = Task(objective="查證", plan=plan)
    loop = AgentLoop(
        str(tmp_path),
        tools=tools,
        budget=BudgetTracker(Budget(max_cost=0.5)),
    )

    result = asyncio.run(loop.run(task))

    assert result.status is TaskStatus.FAILED
    record = result.execution_history[0]
    assert record.status is ToolCallStatus.BLOCKED
    assert "成本預算" in record.error
