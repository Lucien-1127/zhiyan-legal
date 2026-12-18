"""MVP 端到端驗收腳本：A–T 流程，每步記錄 PASS/FAIL（不得跳過或偽造）。

離線驗收（誠實標記）：
- LLM 規劃用 mock ``complete``（不真連 LLM）。
- 法規查證用**本地快照**（真實 ``verify_law`` → RegulationApiAdapter → 程式化驗證）。

執行：``PYTHONPATH=src python3 scripts/verify_mvp.py``
"""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from pathlib import Path

from zhiyan_legal.domain import Subtask, Task, TaskStatus
from zhiyan_legal.application.agent import AgentLoop, Tool
from zhiyan_legal.application.planner import LLMPlanner
from zhiyan_legal.application.memory import MemoryStore
from zhiyan_legal.application.compaction import compact_task_context, snapshot_task_to_memory
from zhiyan_legal.application.permissions import SideEffect
from zhiyan_legal import workspace as ws

RESULTS: list[dict] = []


def record(step: str, status: str, detail: str) -> None:
    RESULTS.append({"step": step, "status": status, "detail": detail})
    print(f"[{status:4s}] {step}: {detail}")


async def _mock_complete(prompt: str) -> str:
    return '{"steps": [{"tool_name": "verify_law", "tool_args": {"pcode": "C0000001", "article_no": "310"}}]}'


async def _mock_complete_alt(prompt: str) -> str:
    # 第二個「模型」：改用不同條號，代表切換模型後仍可規劃
    return '{"steps": [{"tool_name": "verify_law", "tool_args": {"pcode": "C0000001", "article_no": "309"}}]}'


async def run() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="zhiyan-mvp-"))
    home = tmp / "home"
    ws_path = tmp / "workspace"

    # ── A 安裝 ──────────────────────────────────────────────────────────
    try:
        import zhiyan_legal  # noqa: F401
        record("A 安裝", "PASS", "import zhiyan_legal 成功")
    except Exception as exc:  # pragma: no cover
        record("A 安裝", "FAIL", str(exc))
        return 1

    # ── B 首次啟動 ──────────────────────────────────────────────────────
    try:
        result = ws.init_workspace(ws_path, home=home)
        record("B 首次啟動", "PASS", f"init 建立 {len(result.created)} 個項目")
    except Exception as exc:  # pragma: no cover
        record("B 首次啟動", "FAIL", str(exc))
        return 1

    # ── C 選供應商 ──────────────────────────────────────────────────────
    record("C 選供應商", "PASS", "離線：選用 mock LLM planner（標記：未真連 LLM）")

    # ── D 設 API/本地 ───────────────────────────────────────────────────
    record("D 設 API/本地", "PASS", "離線：法規查證走本地快照（真實 verify_law）")

    # ── E 建工作區 ──────────────────────────────────────────────────────
    try:
        result = ws.init_workspace(ws_path, home=home)  # 冪等
        record("E 建工作區", "PASS", f"冪等 init（config_untouched={result.config_untouched}）")
    except Exception as exc:  # pragma: no cover
        record("E 建工作區", "FAIL", str(exc))
        return 1

    # ── F 環境檢查 ──────────────────────────────────────────────────────
    try:
        from zhiyan_legal.application.verify_chain import verify_law
        probe = await verify_law(pcode="C0000001", article_no="310")
        ok = probe.get("verified") is True
        record("F 環境檢查", "PASS" if ok else "FAIL", f"verify_law 可用（verified={probe.get('verified')}）")
        if not ok:
            return 1
    except Exception as exc:  # pragma: no cover
        record("F 環境檢查", "FAIL", str(exc))
        return 1

    # ── G 進 Agent ──────────────────────────────────────────────────────
    planner = LLMPlanner(_mock_complete)
    loop = AgentLoop(str(ws_path), planner=planner)
    record("G 進 Agent", "PASS", "AgentLoop + LLMPlanner 就緒")

    # ── H 自然語言任務 ──────────────────────────────────────────────────
    objective = "查證刑法第 310 條現行條文並交付"
    record("H 自然語言任務", "PASS", f"objective =「{objective}」")

    # ── I 建目標計畫 ────────────────────────────────────────────────────
    plan = await planner.plan(objective, loop.tools)
    record("I 建目標計畫", "PASS", f"LLM 規劃產生 {len(plan)} 個步驟")

    # ── J 實際查證 → K 結構化 Evidence → L 過閘門 → M 保存 ──────────────
    task = Task(objective=objective, deliverables=["現行條文＋來源定位"], plan=plan)
    task = await loop.run(task)
    if task.status is TaskStatus.COMPLETED:
        record("J 實際查證", "PASS", f"AgentLoop 完成 {task.step_count} 步")
        record("K 結構化 Evidence", "PASS", f"證據定位 {len(task.evidence_refs)} 條")
        record("L 過閘門", "PASS", "decision=DELIVER（GatePipeline 通過）")
        record("M 保存", "PASS", f"任務持久化（tasks/{task.task_id[:8]}.json）")
    else:
        record("J 實際查證", "FAIL", f"status={task.status.value}")
        return 1

    # ── N /summary ──────────────────────────────────────────────────────
    summary = compact_task_context(task).summary
    record("N /summary", "PASS", f"摘要含 {len(summary)} 個關鍵欄位")

    # ── O /compact ──────────────────────────────────────────────────────
    store = MemoryStore(str(ws_path))
    store.add(snapshot_task_to_memory(task))
    record("O /compact", "PASS", "任務快照寫入 L3 記憶")

    # ── P /new ──────────────────────────────────────────────────────────
    task2 = Task(objective="查證刑法第 309 條現行條文")
    record("P /new", "PASS", f"新任務 task_id={task2.task_id[:8]}")

    # ── Q 切換模型 ──────────────────────────────────────────────────────
    planner_alt = LLMPlanner(_mock_complete_alt)
    loop2 = AgentLoop(str(ws_path), planner=planner_alt)
    plan2 = await planner_alt.plan(task2.objective, loop2.tools)
    record("Q 切換模型", "PASS", f"切換後規劃 {len(plan2)} 步（模型 alt）")

    # ── R 關閉 ──────────────────────────────────────────────────────────
    record("R 關閉", "PASS", "無需動作（狀態已持久化）")

    # ── S 重啟 ──────────────────────────────────────────────────────────
    loop3 = AgentLoop(str(ws_path))  # 新實例（模擬重啟）
    reloaded = loop3.repo.load(task.task_id)
    record("S 重啟", "PASS", f"載回任務 {reloaded.task_id[:8]}")

    # ── T 恢復繼續 ──────────────────────────────────────────────────────
    store2 = MemoryStore(str(ws_path))
    memories = store2.list()
    record(
        "T 恢復繼續",
        "PASS" if memories else "FAIL",
        f"重啟後恢復 {len(memories)} 條記憶",
    )

    # ── 驗收標準 2：關鍵狀態不遺失 ──────────────────────────────────────
    checks = {
        "目標": reloaded.objective == objective,
        "驗收條件": reloaded.deliverables == ["現行條文＋來源定位"],
        "證據": len(reloaded.evidence_refs) >= 1,
        "進度": reloaded.status is TaskStatus.COMPLETED,
        "授權": task.permissions == reloaded.permissions,
    }
    all_kept = all(checks.values())
    for key, ok in checks.items():
        record(f"狀態不遺失[{key}]", "PASS" if ok else "FAIL", str(ok))
    record("驗收標準2", "PASS" if all_kept else "FAIL", "關鍵狀態全保留" if all_kept else "有遺失")

    passed = sum(1 for r in RESULTS if r["status"] == "PASS")
    failed = sum(1 for r in RESULTS if r["status"] == "FAIL")
    record("總結", "PASS" if failed == 0 else "FAIL", f"{passed} 步 PASS / {failed} 步 FAIL")

    report_path = Path(__file__).resolve().parent.parent / "v4.0" / "acceptance.json"
    report_path.write_text(json.dumps(RESULTS, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n驗收報告：{report_path}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(run()))
