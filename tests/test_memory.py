"""記憶系統 + 上下文壓縮測試（對應 T4 驗收標準）。"""

from __future__ import annotations

import json

from zhiyan_legal.domain import Task, TaskStatus
from zhiyan_legal.application.memory import (
    Memory,
    MemoryLevel,
    MemorySource,
    MemoryStore,
)
from zhiyan_legal.application.compaction import (
    compact_task_context,
    snapshot_task_to_memory,
)


def make_task(**overrides) -> Task:
    kwargs = dict(objective="查證刑法第 310 條現行條文")
    kwargs.update(overrides)
    return Task(**kwargs)


# ── 驗收標準 1：重啟後恢復持久化案件與任務狀態 ────────────────────────


def test_memory_store_recovers_across_instances(tmp_path):
    store = MemoryStore(tmp_path)
    store.add(
        Memory(
            level=MemoryLevel.L2_CASE,
            content="案件A：公然侮辱爭議",
            source=MemorySource.USER,
            verified=True,
        )
    )
    store.add(
        Memory(
            level=MemoryLevel.L3_TASK,
            content="task-1 執行中",
            scope="task",
            verified=True,
        )
    )

    # 模擬重啟：新實例讀回
    store2 = MemoryStore(tmp_path)
    recovered = {m.content for m in store2.list()}

    assert "案件A：公然侮辱爭議" in recovered
    assert "task-1 執行中" in recovered


def test_memory_store_filters_by_level(tmp_path):
    store = MemoryStore(tmp_path)
    store.add(Memory(level=MemoryLevel.L0_SAFETY, content="禁止對外提交文件"))
    store.add(Memory(level=MemoryLevel.L2_CASE, content="案件A"))

    l0 = store.list(level=MemoryLevel.L0_SAFETY)
    assert [m.level for m in l0] == [MemoryLevel.L0_SAFETY]
    assert l0[0].content == "禁止對外提交文件"


# ── 驗收標準 2：壓縮後關鍵欄位仍在 ──────────────────────────────────────


def test_compaction_keeps_objective_evidence_permissions():
    task = make_task(
        deliverables=["現行條文與來源"],
        constraints=["限公開法規"],
        permissions=["查證公開法規"],
        evidence_refs=["https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=C0000001&flno=310"],
    )
    result = compact_task_context(task)

    assert result.summary["objective"] == "查證刑法第 310 條現行條文"
    assert result.summary["permissions"] == ["查證公開法規"]
    assert result.summary["constraints"] == ["限公開法規"]
    assert (
        "https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=C0000001&flno=310"
        in result.summary["evidence_locators"]
    )


def test_compaction_keeps_executed_tools_and_next_action():
    task = make_task()
    task = task.set_next_action("查證後綁定證據")
    task = task.model_copy(
        update={
            "status": TaskStatus.RUNNING,
            "execution_history": [],
        }
    )
    # 用 add_blocker 累積阻塞
    task = task.add_blocker("尚缺第二條證據")

    result = compact_task_context(task)
    assert result.summary["next_action"] == "查證後綁定證據"
    assert "尚缺第二條證據" in result.summary["blockers"]


# ── 驗收標準 3：原始證據原文不被摘要取代 ───────────────────────────────


def test_compaction_does_not_embed_evidence_text():
    original_text = (
        "意圖散布於眾，而指摘或傳述足以毀損他人名譽之事者，"
        "為誹謗罪，處一年以下有期徒刑、拘役或一萬五千元以下罰金。"
    )
    task = make_task(
        evidence_refs=["https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=C0000001&flno=310"]
    )

    result = compact_task_context(task)
    serialized = json.dumps(result.summary, ensure_ascii=False)

    assert original_text not in serialized, "摘要不得嵌入證據原文"
    assert "flno=310" in serialized, "摘要應保留證據定位"


def test_compaction_preserves_evidence_in_source():
    """原文保留在證據儲存，摘要只存定位（可從定位回查原文）。"""

    locator = "https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=C0000001&flno=310"
    original_text = "意圖散布於眾…"
    # 模擬證據儲存：locator → original_text
    evidence_store = {locator: original_text}

    task = make_task(evidence_refs=[locator])
    result = compact_task_context(task)

    # 摘要只存定位，原文仍可從證據儲存取得
    assert result.evidence_locators == [locator]
    assert evidence_store[result.evidence_locators[0]] == original_text


# ── 不把模型推論當已驗證事實 ───────────────────────────────────────────


def test_model_inference_not_verified():
    model_mem = Memory(
        level=MemoryLevel.L4_DIALOG,
        content="模型推測：本案可能構成誹謗",
        source=MemorySource.MODEL,
        verified=False,
    )
    assert model_mem.verified is False

    evidence_mem = Memory(
        level=MemoryLevel.L2_CASE,
        content="刑法第310條現行條文（已查證）",
        source=MemorySource.EVIDENCE,
        verified=True,
    )
    assert evidence_mem.verified is True


# ── snapshot：任務進度 → L3 記憶 ───────────────────────────────────────


def test_snapshot_task_to_memory(tmp_path):
    task = make_task(evidence_refs=["https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=C0000001&flno=310"])
    task = task.transition(TaskStatus.PLANNING).transition(TaskStatus.RUNNING)

    memory = snapshot_task_to_memory(task)
    store = MemoryStore(tmp_path)
    store.add(memory)

    # 重啟後可恢復任務狀態輪廓
    recovered = store.get(memory.memory_id)
    assert recovered.level is MemoryLevel.L3_TASK
    assert recovered.verified is True
    assert "查證刑法第 310 條現行條文" in recovered.content


def test_memory_update_bumps_version(tmp_path):
    store = MemoryStore(tmp_path)
    mem = store.add(Memory(level=MemoryLevel.L1_PREFERENCE, content="偏好模型 ollama"))

    updated = store.update(mem.memory_id, content="偏好模型 qwen2.5")

    assert updated.version == 2
    assert updated.content == "偏好模型 qwen2.5"
