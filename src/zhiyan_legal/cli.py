"""
Zhiyan AI Legal System — CLI entry point.

Usage:
    # With the installed Hermes skill (recommended)
    hermes> /zhiyan <query>

    # Standalone Python CLI (any API provider)
    python -m zhiyan_legal <query>
    python -m zhiyan_legal <query> --dry-run
    python -m zhiyan_legal <query> --model gpt-5.1
    python -m zhiyan_legal --list-tasks
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys

from .manifest import get_load_order, EXCLUDED_DIRS, DOCS_DIR
from .router import route, describe_route, KEYWORD_MAP
from .loader import compose, count_tokens
from .application import ZhiyanApplicationEngine


# v4.0 子命令（dispatch 到對應 cli 模組）；其餘走 legacy query 路徑。
_SUBCOMMANDS = frozenset({"init", "workspace", "auth", "agent"})


def setup_logging(level: str = "WARNING") -> None:
    """Configure the zhiyan_legal logger (default: WARNING to suppress noise)."""
    logging.basicConfig(
        format="%(levelname)s | %(name)s | %(message)s",
        level=getattr(logging, level.upper(), logging.WARNING),
    )


def print_task_list() -> None:
    """Print all supported task types with descriptions and sample keywords."""
    seen_descriptions = set()
    print("📋 支援的任務類型\n")
    # Collect keyword samples per task from KEYWORD_MAP
    task_keywords: dict[str, list[str]] = {}
    for kw, task in sorted(KEYWORD_MAP.items(), key=lambda x: -len(x[0])):
        if task not in task_keywords:
            task_keywords[task] = []
        if len(task_keywords[task]) < 3:
            task_keywords[task].append(kw)

    # Ordered display: SAFETY first, then route order, then personas, then litigation
    order = ["SAFETY", "SIMULATION", "QC", "RESEARCH", "REPORT",
             "CONSULTANT", "TA", "TUTOR", "LEGAL_WRITER", "LITIGATION"]
    for task in order:
        desc = describe_route(task)
        keywords = task_keywords.get(task, [])
        kw_str = "、".join(keywords) if keywords else "（預設）"
        print(f"  {task:15s}  {desc}")
        print(f"  {'':15s}  範例關鍵字：{kw_str}\n")


def _run_verify(args) -> None:
    """查證入口：走端到端查證鏈（查證 → 驗證 → 綁定 → 閘門 → 受控交付）。

    回傳結構化結果：decision、verified、evidence、citations。
    與 dry-run 明確區分：dry-run 只組 prompt，本入口實際查證。
    """

    from .application.verify_chain import verify_law

    if args.verify_judgment:
        payload = {
            "verified": False,
            "decision": "STOP",
            "error_message": "判決查證尚未實作（P0 僅支援法規查證）",
            "evidence": [],
            "citations": [],
        }
    else:
        payload = asyncio.run(
            verify_law(
                law_name=args.verify_law or "",
                pcode=args.pcode or "",
                article_no=args.article or "",
            )
        )
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def main():
    # ── v4.0 子命令 dispatch（zhiyan init / workspace / auth）──
    argv = sys.argv[1:]
    if argv and argv[0] in _SUBCOMMANDS:
        if argv[0] == "auth":
            from .auth_cli import dispatch as auth_dispatch

            raise SystemExit(auth_dispatch(argv[1:]))
        if argv[0] == "agent":
            from .application.agent_cli import main as agent_main

            raise SystemExit(agent_main(argv[1:]))
        from .workspace_cli import dispatch

        raise SystemExit(dispatch(argv))

    parser = argparse.ArgumentParser(
        description="智研AI法律工作站 — Zhiyan AI Legal System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m zhiyan_legal "什麼是公然侮辱罪?"                    # QC (default)
  python -m zhiyan_legal "查台灣最新 deepfake 立法"              # RESEARCH
  python -m zhiyan_legal "幫我把這些資料整理成報告" --dry-run    # REPORT (no API call)
  python -m zhiyan_legal "我不想活了"                            # SAFETY (override)
  python -m zhiyan_legal --list-tasks                            # 列出所有任務類型
  python -m zhiyan_legal "假設某判決已作廢" --simulate            # 模擬模式
        """,
    )
    parser.add_argument("query", nargs="*", help="你的法律問題或案件事實")
    parser.add_argument("--dry-run", action="store_true", help="模擬執行，不呼叫 API（免費）")
    parser.add_argument("--model", "-m", default=None, help="指定模型 (預設: ZHIYAN_MODEL 或 gpt-5.1)")
    parser.add_argument("--task", "-t", default=None,
                        help="強制指定任務類別 (預設: 自動路由)")
    parser.add_argument("--list-tasks", action="store_true",
                        help="列出所有支援的任務類型與範例關鍵字")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="顯示除錯日誌")
    parser.add_argument("--simulate", action="store_true",
                        help="啟用模擬模式（接受假設前提推演）")
    parser.add_argument("--output", choices=["text", "json"], default="text",
                        help="輸出格式（預設 text，json 輸出結構化資料）")
    parser.add_argument("--verify-law", metavar="NAME", default=None,
                        help="查證法規條文並回傳結構化 Evidence")
    parser.add_argument("--verify-judgment", metavar="KEYWORD", default=None,
                        help="查證判決並回傳結構化 Evidence")
    parser.add_argument("--article", metavar="NO", default="",
                        help="配合 --verify-law 指定條號")
    parser.add_argument("--pcode", metavar="PCODE", default="",
                        help="配合 --verify-law 指定法規代碼（取代名稱解析）")

    args = parser.parse_args()

    # Set up logging
    setup_logging("DEBUG" if args.verbose else "WARNING")

    # ── --list-tasks ──
    if args.list_tasks:
        print_task_list()
        return

    # ── 查證入口（verify）：查證後回傳結構化 Evidence，不做模型推論 ──
    if args.verify_law or args.verify_judgment:
        _run_verify(args)
        return

    # ── Require query ──
    if not args.query:
        parser.print_help()
        sys.exit(1)

    query = " ".join(args.query)

    # ── 1. Route ──
    task = args.task or route(query)
    sim_mode = args.simulate or (task == "SIMULATION")

    # ── 2. Load documents ──
    file_paths = get_load_order(task)
    system_prompt = compose(file_paths, simulation_mode=sim_mode)
    token_estimate = count_tokens(system_prompt)

    # ── 3. Display or output ──
    if args.output == "json":
        result_data = {
            "query": query,
            "task": task,
            "task_description": describe_route(task),
            "simulation_mode": sim_mode,
            "documents_loaded": len(file_paths),
            "token_estimate": token_estimate,
        }
        if args.dry_run:
            result_data["response"] = f"[DRY-RUN] 不呼叫 provider：{query}"
        else:
            context, meta, content = asyncio.run(
                ZhiyanApplicationEngine().query_async(query, task=task, model=args.model)
            )
            result_data.update({
                "response": content,
                "decision": meta.decision.value,
                "answer_meta": meta.model_dump(mode="json"),
                "execution_id": context.execution_id,
            })
        print(json.dumps(result_data, ensure_ascii=False, indent=2))
        return

    # ── Text output ──
    if sim_mode:
        print(f"🔀 Routed as: {describe_route(task)}")
        print("🧪 模擬模式已啟用 — 接受假設前提推演")
    else:
        print(f"🔀 Routed as: {describe_route(task)}")
    print(f"📄 Loading {len(file_paths)} document(s)...")
    print(f"📊 System prompt: ~{token_estimate:,} tokens")

    # ── 3. Run through the canonical application boundary ──
    if args.dry_run:
        result = f"[DRY-RUN] 不呼叫 provider：{query}"
    else:
        _, meta, result = asyncio.run(
            ZhiyanApplicationEngine().query_async(query, task=task, model=args.model)
        )
        if meta.decision.value != "DELIVER":
            print(f"\n決策：{meta.decision.value}")

    if result:
        print("\n" + "=" * 60)
        print("📋 RESPONSE")
        print("=" * 60)
        print(result)


if __name__ == "__main__":
    main()
