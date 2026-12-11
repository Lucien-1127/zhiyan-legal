"""v4.0 工作區子命令：``zhiyan init`` 與 ``zhiyan workspace``。

輸出採 JSON（結構化、可程式化測試）；人類可讀列表僅用於 ``workspace list``。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from . import workspace as ws


def default_workspace_path(home: Path | None = None) -> Path:
    """未指定 --dir 時的預設工作區目錄。"""

    return (home or ws.default_home()) / "workspace"


def _cmd_init(args: argparse.Namespace) -> int:
    target = args.dir or str(default_workspace_path())
    result = ws.init_workspace(target, name=args.name)
    print(
        json.dumps(
            {
                "path": str(result.path),
                "name": result.name,
                "created": list(result.created),
                "already_existed": list(result.already_existed),
                "config_untouched": result.config_untouched,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def _cmd_workspace_list() -> int:
    records = ws.list_workspaces()
    current = ws.current_workspace()
    current_name = current.name if current else None
    if not records:
        print("（尚未建立任何工作區）")
        return 0
    for record in records:
        marker = "*" if record.name == current_name else " "
        print(f"{marker} {record.name}\t{record.path}")
    return 0


def _cmd_workspace_current() -> int:
    current = ws.current_workspace()
    if current is None:
        print("（無目前工作區）")
        return 1
    print(
        json.dumps(
            {"name": current.name, "path": str(current.path)},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def _cmd_workspace_switch(name: str | None) -> int:
    if not name:
        print("錯誤：請指定工作區名稱：zhiyan workspace switch <name>", file=sys.stderr)
        return 2
    try:
        record = ws.switch_workspace(name)
    except ValueError as exc:
        print(f"錯誤：{exc}", file=sys.stderr)
        return 1
    print(
        json.dumps(
            {"name": record.name, "path": str(record.path)},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def _cmd_workspace(args: argparse.Namespace) -> int:
    if args.action == "list":
        return _cmd_workspace_list()
    if args.action == "current":
        return _cmd_workspace_current()
    return _cmd_workspace_switch(args.name)


def build_parser() -> argparse.ArgumentParser:
    """建立 v4.0 子命令 parser。"""

    parser = argparse.ArgumentParser(
        prog="zhiyan",
        description="智研AI法律工作站 — Zhiyan Legal Agent v4.0",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="建立（或初始化）個人工作區")
    p_init.add_argument("--dir", "-d", default=None, help="工作區目錄（預設 ~/.config/zhiyan/workspace）")
    p_init.add_argument("--name", "-n", default=None, help="工作區名稱（預設目錄名）")

    p_ws = sub.add_parser("workspace", help="管理工作區（list/switch/current）")
    p_ws.add_argument("action", choices=["list", "switch", "current"])
    p_ws.add_argument("name", nargs="?", default=None, help="工作區名稱（switch 時必要）")

    return parser


def dispatch(argv: Sequence[str]) -> int:
    """處理 v4.0 子命令，回傳 exit code。"""

    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "init":
        return _cmd_init(args)
    return _cmd_workspace(args)


__all__ = ["dispatch", "build_parser", "default_workspace_path"]
