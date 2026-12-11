"""``zhiyan auth``：BYOK 憑證安全輸入與儲存。

API key 以 ``getpass`` 互動輸入（不顯示），寫入全域 credentials.toml（0600）。
所有輸出皆遮罩 key，不洩漏至 stdout／日誌。
"""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from typing import Sequence

from .credentials import load_credentials, mask_secret, save_credentials

# provider 需求：name -> (需要 api key, 需要 base_url)
_PROVIDER_REQUIREMENTS: dict[str, tuple[bool, bool]] = {
    "openai": (True, False),
    "deepseek": (True, False),
    "gemini": (True, False),
    "openrouter": (True, False),
    "openai_compat": (True, True),
    "ollama": (False, False),
}


def _masked(values: dict[str, str]) -> dict[str, str]:
    return {
        key: (mask_secret(value) if "key" in key.lower() else value)
        for key, value in values.items()
    }


def _cmd_auth_set(args: argparse.Namespace) -> int:
    name = args.provider
    if name not in _PROVIDER_REQUIREMENTS:
        print(f"錯誤：未知 provider「{name}」", file=sys.stderr)
        return 1
    requires_key, requires_base_url = _PROVIDER_REQUIREMENTS[name]
    if requires_base_url and not args.base_url:
        print(f"錯誤：provider「{name}」需指定 --base-url", file=sys.stderr)
        return 2

    values: dict[str, str] = {}
    if requires_key:
        api_key = (args.key or getpass.getpass(f"{name} API key（輸入不顯示）：")).strip()
        if not api_key:
            print("錯誤：API key 不可為空", file=sys.stderr)
            return 2
        values["api_key"] = api_key
    if args.base_url:
        values["base_url"] = args.base_url.strip()
    if args.model:
        values["model"] = args.model.strip()

    path = save_credentials(name, values)
    print(
        json.dumps(
            {"provider": name, "saved": _masked(values), "path": str(path)},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def _cmd_auth_list() -> int:
    creds = load_credentials()
    if not creds:
        print("（尚未設定任何憑證）")
        return 0
    for section, values in creds.items():
        print(
            json.dumps(
                {"provider": section, "values": _masked(values)},
                ensure_ascii=False,
            )
        )
    return 0


def _cmd_auth(args: argparse.Namespace) -> int:
    if args.auth_action == "set":
        return _cmd_auth_set(args)
    return _cmd_auth_list()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zhiyan auth",
        description="設定或列出 BYOK 憑證（API key 安全輸入，不入 git）",
    )
    sub = parser.add_subparsers(dest="auth_action", required=True)

    p_set = sub.add_parser("set", help="設定 provider 憑證")
    p_set.add_argument("provider", help="provider 名稱（openai/deepseek/gemini/openrouter/openai_compat/ollama）")
    p_set.add_argument("--base-url", default=None, help="endpoint（openai_compat 必填；ollama 可選）")
    p_set.add_argument("--model", default=None, help="預設模型")
    p_set.add_argument("--key", default=None, help="API key（省略則 getpass 互動輸入）")

    sub.add_parser("list", help="列出已設定憑證（遮罩顯示）")
    return parser


def dispatch(argv: Sequence[str]) -> int:
    args = build_parser().parse_args(argv)
    return _cmd_auth(args)


__all__ = ["dispatch", "build_parser", "mask_secret"]
