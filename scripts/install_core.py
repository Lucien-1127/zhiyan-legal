"""互動式安裝嚮導（HERMES 風格）—— 環境檢查與步驟決策的核心邏輯。

把「檢查 → 判斷 → 下一步」的決策從互動 UI 中抽離，方便離線測試。
互動層（print / input）在 ``install_cli.py``。
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Step:
    """單一環境檢查步驟的結果。"""

    name: str          # 檢查項名稱（python / pip / git / project）
    ok: bool           # 是否已就緒
    detail: str        # 詳細說明（版本、路徑等）
    action: str        # 未就緒時建議的動作（"install" / "manual" / ""）
    handled: bool = False  # 是否已在本流程中處理


def command_exists(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def python_version(python: str = "python3") -> str:
    try:
        out = subprocess.run(
            [python, "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
            capture_output=True, text=True, timeout=10,
        )
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def pip_available(python: str = "python3") -> bool:
    try:
        out = subprocess.run(
            [python, "-m", "pip", "--version"],
            capture_output=True, text=True, timeout=10,
        )
        return out.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def check_environment(python: str = "python3") -> list[Step]:
    """檢查乾淨環境，回傳逐步結果（順序即安裝流程）。"""

    steps: list[Step] = []

    # 1. Python
    if command_exists(python):
        ver = python_version(python)
        steps.append(Step("python", True, f"Python {ver}", ""))
    else:
        steps.append(Step("python", False, "未找到 python3", "install"))

    # 2. pip
    if pip_available(python):
        steps.append(Step("pip", True, "pip 可用", ""))
    else:
        steps.append(Step("pip", False, "未找到 pip", "install"))

    # 3. git
    if command_exists("git"):
        steps.append(Step("git", True, "git 可用", ""))
    else:
        steps.append(Step("git", False, "未找到 git（僅 clone 需要）", "optional"))

    return steps


def install_action(step: Step) -> str:
    """回傳該步驟的安裝動作指令（供互動層執行）。"""

    if step.ok:
        return ""
    if step.name == "python":
        if command_exists("pkg"):
            return "pkg install -y python"
        if command_exists("apt-get"):
            return "sudo apt-get update -y && sudo apt-get install -y python3 python3-venv python3-pip"
        if command_exists("brew"):
            return "brew install python"
        return "manual"
    if step.name == "pip":
        return "python3 -m ensurepip --upgrade"
    if step.name == "git":
        if command_exists("pkg"):
            return "pkg install -y git"
        if command_exists("apt-get"):
            return "sudo apt-get install -y git"
        if command_exists("brew"):
            return "brew install git"
        return "manual"
    return ""


def summary(steps: list[Step]) -> dict:
    """彙整檢查結果：ready / missing / optional_missing。"""

    ready = [s for s in steps if s.ok]
    missing = [s for s in steps if not s.ok and s.action == "install"]
    optional = [s for s in steps if not s.ok and s.action == "optional"]
    return {
        "ready": [s.name for s in ready],
        "missing": [s.name for s in missing],
        "optional_missing": [s.name for s in optional],
        "all_required_ready": not missing,
    }


__all__ = ["Step", "check_environment", "install_action", "summary"]
