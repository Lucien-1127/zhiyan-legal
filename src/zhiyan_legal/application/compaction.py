"""上下文壓縮：保留關鍵資訊，證據只存定位、不存原文。

壓縮後必須保留（ROADMAP T4）：
目標、驗收條件、授權/禁止、鎖定決策、已查證證據定位、
已執行工具、失敗/阻塞、下一步。

關鍵不變式：原始案件文件／引註／證據的**原文**不被摘要取代——
摘要只存證據「定位」（locator），原文保留在證據儲存。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..domain import Task
from .memory import Memory, MemoryLevel, MemorySource


@dataclass(frozen=True)
class CompactionResult:
    """壓縮結果：結構化摘要 + 證據定位 + 被壓縮的原始內容量。"""

    summary: dict[str, Any]
    evidence_locators: list[str]
    dropped: int


def compact_task_context(task: Task) -> CompactionResult:
    """把 Task 執行狀態壓縮為結構化摘要。

    摘要保留關鍵欄位；證據只保留定位（``task.evidence_refs``），
    不嵌入證據原文。``dropped`` 為本次壓縮捨棄的長內容量（字元數），
    供成本/預算層評估。
    """

    # 被捨棄的長內容：執行歷史的輸出入摘要（僅統計長度，不保留全文）。
    dropped = sum(
        len(record.input_summary) + len(record.output_summary)
        for record in task.execution_history
    )

    summary: dict[str, Any] = {
        "objective": task.objective,
        "deliverables": list(task.deliverables),
        "constraints": list(task.constraints),
        "permissions": list(task.permissions),
        "status": task.status.value,
        "next_action": task.next_action,
        "executed_tools": [record.tool_name for record in task.execution_history],
        "blockers": list(task.blockers),
        "evidence_locators": list(task.evidence_refs),
    }
    return CompactionResult(
        summary=summary,
        evidence_locators=list(task.evidence_refs),
        dropped=dropped,
    )


def snapshot_task_to_memory(task: Task) -> Memory:
    """把任務進度快照存成 L3 記憶（重啟後可恢復任務狀態輪廓）。"""

    result = compact_task_context(task)
    return Memory(
        level=MemoryLevel.L3_TASK,
        content=task.objective,
        source=MemorySource.SYSTEM,
        scope="task",
        sensitivity="medium",
        tags=["task", task.status.value],
        verified=True,  # 任務狀態是系統事實，非模型推論
    ).model_copy(
        update={
            # 將結構化摘要附加為 tags 之外的內容（避免污染 tags）。
            "content": _serialize(result.summary),
        }
    )


def _serialize(summary: dict[str, Any]) -> str:
    import json

    return json.dumps(summary, ensure_ascii=False)


__all__ = [
    "CompactionResult",
    "compact_task_context",
    "snapshot_task_to_memory",
]
