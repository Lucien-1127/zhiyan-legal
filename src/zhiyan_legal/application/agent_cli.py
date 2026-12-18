"""互動式 Agent CLI（``zhiyan agent``）：對話式 REPL。

像對話一樣來回互動：使用者輸入自然語言任務或斜線命令，
Agent 理解、查證、執行工具、回報，並把任務狀態持久化（可中斷恢復）。

規劃來源：
- 有 provider（Ollama／雲端）→ LLMPlanner 做自然語言→plan。
- 無 provider → 規則式解析「查證 <pcode> 第<N>條」這類明確請求，離線可用。
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
from pathlib import Path
from typing import Sequence

from ..domain import Task, TaskStatus
from .agent import AgentLoop, RuleBasedPlanner, VerificationTarget, default_tools
from .compaction import compact_task_context, snapshot_task_to_memory
from .memory import MemoryStore
from .task_repository import TaskRepository
from .verify_chain import verify_law


def parse_verification(text: str) -> VerificationTarget | None:
    """規則式解析「查證 C0000001 第310條」這類明確請求。

    無 provider 時的離線 fallback；模糊自然語言需 LLM（provider）。
    """

    pcode_match = re.search(r"\b([A-Z]\d{7})\b", text)
    article_match = re.search(r"第\s*(\d+)\s*條", text)
    if pcode_match and article_match:
        return VerificationTarget(
            pcode=pcode_match.group(1),
            article_no=article_match.group(1),
        )
    return None


def _confidence(payload: dict) -> str:
    """從查證結果推信心指標（Hermes 風格：✅/⚠️/❌）。"""

    if not payload.get("verified"):
        return "❌ 信心：低"
    if payload.get("human_review_required"):
        return "⚠️ 信心：中"
    return "✅ 信心：高"


def _print_verification(payload: dict) -> None:
    print(f"  {_confidence(payload)}")
    if payload.get("verified"):
        evidence = payload.get("evidence") or []
        first = evidence[0] if evidence else {}
        print(f"    來源：{first.get('locator', '')}")
        original = (first.get("original_text") or "").strip()
        if original:
            print(f"    條文：{original}")
    else:
        print(f"    原因：{payload.get('error_message', '未知原因')}")


def _print_help() -> None:
    print(
        "命令：\n"
        "  <自然語言>         輸入法律任務（例如：查證 C0000001 第310條）\n"
        "  /summary           顯示目前任務摘要\n"
        "  /list              列出所有任務\n"
        "  /resume <task_id>  查看指定任務\n"
        "  /new               開新任務\n"
        "  /quit              離開"
    )


async def run_agent_repl(workspace_path: str, planner=None) -> None:
    repo = TaskRepository(workspace_path)
    store = MemoryStore(workspace_path)
    tools = default_tools()
    current_task: Task | None = None

    print("智研 Agent v4.0 — 互動模式")
    print("輸入法律任務或 /help 看命令，/quit 離開\n")

    while True:
        try:
            line = input("智研> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n掰掰")
            break

        if not line:
            continue

        # ── 斜線命令 ───────────────────────────────────────────────────
        if line.startswith("/"):
            cmd, _, arg = line.partition(" ")
            cmd = cmd.strip()
            arg = arg.strip()
            if cmd in ("/quit", "/exit"):
                print("掰掰")
                break
            if cmd == "/help":
                _print_help()
            elif cmd == "/summary":
                if current_task is None:
                    print("  （目前沒有任務）")
                else:
                    summary = compact_task_context(current_task).summary
                    print(f"  目標：{summary['objective']}")
                    print(f"  狀態：{summary['status']}")
                    print(f"  證據：{len(summary['evidence_locators'])} 條")
                    if summary["blockers"]:
                        print(f"  阻塞：{'; '.join(summary['blockers'])}")
            elif cmd == "/list":
                tasks = repo.list()
                if not tasks:
                    print("  （沒有任務）")
                for t in tasks:
                    mark = "*" if current_task and t.task_id == current_task.task_id else " "
                    print(f"  {mark} {t.task_id[:8]}  {t.status.value:10s} {t.objective[:32]}")
            elif cmd == "/new":
                current_task = None
                print("  新任務開始")
            elif cmd == "/resume":
                if not arg:
                    print("  用法：/resume <task_id>")
                else:
                    try:
                        t = repo.load(arg)
                        current_task = t
                        print(f"  載入 {t.task_id[:8]}（{t.status.value}）")
                    except KeyError:
                        print(f"  找不到任務：{arg}")
            else:
                print(f"  未知命令：{cmd}（/help 看幫助）")
            continue

        # ── 普通輸入 → 查證或任務 ──────────────────────────────────────
        target = parse_verification(line)
        if target is not None:
            payload = await verify_law(
                pcode=target.pcode or "",
                article_no=target.article_no or "",
            )
            _print_verification(payload)
        elif planner is not None:
            task = Task(objective=line)
            loop = AgentLoop(str(workspace_path), planner=planner, tools=tools)
            result = await loop.run(task)
            current_task = result
            store.add(snapshot_task_to_memory(result))
            if result.status is TaskStatus.COMPLETED:
                print(f"  ✅ 信心：高（{result.step_count} 步查證）")
                for ref in result.evidence_refs:
                    print(f"    來源：{ref}")
            else:
                blockers = "; ".join(result.blockers) or "無完成證據"
                print(f"  ❌ 信心：低（{blockers}）")
        else:
            print("  （無法理解輸入，也未設定 provider。）")
            print("   離線用法：查證 <pcode> 第<N>條，例如「查證 C0000001 第310條」")
            print("   或先 zhiyan auth set 設定 provider 以支援自然語言理解。")


def _default_workspace_path() -> str:
    """預設工作區目錄（內聯，避免 application 層 import 根層）。"""

    env = os.environ.get("ZHIYAN_HOME", "").strip()
    home = Path(env).expanduser() if env else Path.home() / ".config" / "zhiyan"
    return str(home / "workspace")


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="zhiyan agent", description="互動式 Agent")
    parser.add_argument("--dir", "-d", default=None, help="工作區目錄")
    args = parser.parse_args(argv)

    workspace = args.dir or _default_workspace_path()

    planner = None
    try:
        from ..providers import ProviderRegistry

        registry = ProviderRegistry.from_env()
        if len(registry) > 0:
            from .planner import LLMPlanner

            planner = LLMPlanner.from_registry(registry)
    except Exception:
        planner = None

    try:
        asyncio.run(run_agent_repl(workspace, planner=planner))
    except KeyboardInterrupt:
        pass
    return 0


__all__ = ["run_agent_repl", "parse_verification", "main"]
