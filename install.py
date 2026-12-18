#!/usr/bin/env python3
"""智研 Legal — 互動式安裝嚮導（HERMES 風格 + 設計感）。

像對話一樣逐步引導：檢查環境 → 顯示結果 → 缺什麼讓你選 → 安裝 → 驗證。
設計語言：青色標題、綠色成功、黃色提示、紅色錯誤、進度指示、選單互動。

用法：
    python3 install.py
    # 或
    bash install.sh        # 一行轉接
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

# ── 路徑：讓 scripts/install_core.py 可被 import ──────────────
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, "scripts"))

from install_core import check_environment, install_action, summary  # noqa: E402


# ── 顏色與樣式 ──────────────────────────────────────────────
class C:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    RED = "\033[31m"
    CYAN = "\033[36m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"


def _c(code: str, text: str) -> str:
    return f"{code}{text}{C.RESET}"


def ok(text: str) -> str:
    return _c(C.GREEN + C.BOLD, "✓") + " " + text


def warn(text: str) -> str:
    return _c(C.YELLOW + C.BOLD, "!") + " " + text


def fail(text: str) -> str:
    return _c(C.RED + C.BOLD, "✗") + " " + text


def dim(text: str) -> str:
    return _c(C.DIM, text)


def bold(text: str) -> str:
    return _c(C.BOLD, text)


def cyan(text: str) -> str:
    return _c(C.CYAN + C.BOLD, text)


RULE = _c(C.DIM, "─" * 52)


# ── 畫面元件 ────────────────────────────────────────────────
def banner() -> None:
    print()
    print(f"  {cyan('⚖️  智研 Legal')} — {bold('互動式安裝')}")
    print(f"  {dim('先檢查環境，缺什麼一步步跟你確認，你決定每一步')}")
    print(f"  {RULE}")
    print()


def step_header(current: int, total: int, name: str) -> None:
    print(f"  {_c(C.DIM, f'[{current}/{total}]')} {bold(name)}")


def choose(title: str, options: list[tuple[str, str]]) -> int:
    """數字選單；回傳 1-based 選擇。"""
    print(f"  {warn(title)}")
    print()
    for i, (label, desc) in enumerate(options, 1):
        print(f"    {_c(C.BOLD, str(i))}) {bold(label)}   {dim(desc)}")
    print()
    while True:
        try:
            ans = input(f"  {_c(C.CYAN, '→')} 請選擇 [1-{len(options)}]：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n")
            return 0
        if ans.isdigit() and 1 <= int(ans) <= len(options):
            return int(ans)
        print(f"  {dim('（請輸入 1-' + str(len(options)) + '）')}")


def confirm(question: str, default: bool = True) -> bool:
    hint = "Y/n" if default else "y/N"
    try:
        ans = input(f"  {_c(C.CYAN, '→')} {question} [{hint}]：").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print("\n")
        return False
    if ans == "":
        return default
    return ans in ("y", "yes", "是", "1")


def run(cmd: str, *, quiet: bool = True) -> tuple[int, str]:
    """執行 shell 命令，回傳 (returncode, 最後一行輸出)。"""
    try:
        r = subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=600,
        )
        tail = (r.stdout or r.stderr or "").strip().splitlines()
        return r.returncode, tail[-1] if tail else ""
    except subprocess.SubprocessError as e:
        return 1, str(e)


def install_python() -> bool:
    action = install_action(__import__("install_core").Step("python", False, "", "install"))
    if action == "manual":
        print(f"  {fail('本平台無法自動安裝 Python，請手動安裝 3.10+ 後重跑')}")
        return False
    print(f"  {dim('執行：')}{action}")
    code, _ = run(action)
    if code == 0:
        print(f"  {ok('Python 安裝完成')}")
        return True
    print(f"  {fail('Python 安裝失敗（code=' + str(code) + '），請手動安裝')}")
    return False


def install_project() -> bool:
    """安裝 zhiyan-legal（pip install -e .，失敗則 fallback --no-deps）。"""
    print(f"  {dim('安裝建置工具 setuptools / wheel…')}")
    run(f"{sys.executable} -m pip install --quiet setuptools wheel")

    print(f"  {dim('安裝 zhiyan-legal…')}")
    code, _ = run(f"{sys.executable} -m pip install -e .")
    if code == 0:
        return True
    print(f"  {warn('完整安裝失敗，改用 --no-deps（跳過已裝依賴，適合編譯受限環境）')}")
    code2, _ = run(f"{sys.executable} -m pip install -e . --no-deps --no-build-isolation")
    return code2 == 0


def verify() -> list[str]:
    """驗證安裝結果，回傳可用的命令清單。"""
    found = []
    for cmd in ("zhiyan", "zhiyan-legal", "zhiyan-judgment-rag"):
        if shutil.which(cmd):
            found.append(cmd)
    return found


def finish(commands: list[str]) -> None:
    print()
    print(f"  {RULE}")
    print()
    if commands:
        print(f"  {ok('安裝完成')}  {dim('可用命令：')}{dim(', '.join(commands))}")
    else:
        print(f"  {warn('安裝完成，但命令未進 PATH')}  {dim('可用 python3 -m zhiyan_legal 代替')}")
    print()
    print(f"  {bold('下一步')}")
    print(f"    {dim('▸')} zhiyan init --dir ~/zhiyan-workspace")
    print(f"    {dim('▸')} zhiyan auth set openai")
    print(f"    {dim('▸')} zhiyan-legal --verify-law \"刑法\" --pcode C0000001 --article 310")
    print()


def main() -> int:
    banner()

    # ── 1. 環境檢查 ─────────────────────────────────────────
    print(f"  {bold('第一步 · 檢查環境')}")
    print()
    steps = check_environment()
    total = len(steps) + 2  # 環境 + 安裝 + 驗證

    for idx, s in enumerate(steps, 1):
        step_header(idx, total, {"python": "檢查 Python3", "pip": "檢查 pip", "git": "檢查 git"}[s.name])
        if s.ok:
            print(f"    {ok(s.detail)}")
            continue

        if s.name == "python":
            print(f"    {fail(s.detail)}")
            choice = choose("Python 是必要項目，要怎麼處理？", [
                ("幫我安裝", "依平台自動裝（pkg / apt / brew）"),
                ("我自己裝好了，重新檢查", "改天裝好再跑一次"),
            ])
            if choice == 1:
                if not install_python():
                    return 1
                print()
                return main()  # 重新檢查
            return 1

        if s.name == "pip":
            print(f"    {fail(s.detail)}")
            choice = choose("pip 是必要項目，要怎麼處理？", [
                ("幫我安裝", "用 ensurepip 或 get-pip.py"),
                ("我自己裝好了，重新檢查", ""),
            ])
            if choice == 1:
                run(f"{sys.executable} -m ensurepip --upgrade")
            print()

        if s.name == "git":
            print(f"    {warn(s.detail)}")
            choice = choose("git 只用來 clone，pip 安裝可跳過。要處理嗎？", [
                ("跳過（不用 git）", "直接用 pip 安裝"),
                ("幫我安裝 git", "依平台自動裝"),
            ])
            if choice == 2:
                action = install_action(s)
                if action and action != "manual":
                    run(action)
            print()

    # ── 2. 安裝 ─────────────────────────────────────────────
    step_header(4, total, "安裝 zhiyan-legal")
    print()
    if not confirm("要現在安裝嗎？"):
        print(f"  {dim('已取消，隨時可重新執行本嚮導')}")
        return 0
    print()
    if not install_project():
        print(f"  {fail('安裝失敗')}")
        return 1
    print(f"  {ok('zhiyan-legal 安裝完成')}")
    print()

    # ── 3. 驗證 ─────────────────────────────────────────────
    step_header(5, total, "驗證安裝結果")
    print()
    commands = verify()
    finish(commands)
    return 0


if __name__ == "__main__":
    sys.exit(main())
