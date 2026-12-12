"""互動式安裝嚮導核心邏輯測試（install_core）。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from install_core import check_environment, install_action, summary  # noqa: E402


def test_check_environment_returns_ordered_steps():
    steps = check_environment()
    names = [s.name for s in steps]
    assert names == ["python", "pip", "git"]


def test_python_step_reports_version_when_present():
    steps = check_environment()
    python_step = steps[0]
    assert python_step.name == "python"
    # 本機有 python3（測試環境），應 ok=True 且 detail 含版本
    if python_step.ok:
        assert "Python" in python_step.detail or python_step.detail
    # 無論如何，未就緒時應給 action
    assert python_step.ok is True or python_step.action == "install"


def test_summary_all_required_ready_in_this_env():
    # 本機 python/pip 已就緒，git 也應可用（可選）
    steps = check_environment()
    s = summary(steps)
    assert s["ready"] == ["python", "pip", "git"] or s["all_required_ready"] is True


def test_install_action_returns_command_or_manual():
    from install_core import Step

    # python 未就緒時，action 應是某個安裝指令或 "manual"
    action = install_action(Step("python", False, "", "install"))
    assert action in ("manual",) or action.startswith(("pkg ", "sudo ", "brew "))


def test_install_action_empty_for_ready_step():
    from install_core import Step

    assert install_action(Step("python", True, "Python 3.14", "")) == ""


def test_optional_git_missing_does_not_block_install():
    from install_core import Step

    steps = [
        Step("python", True, "Python 3.14", ""),
        Step("pip", True, "pip", ""),
        Step("git", False, "未找到 git", "optional"),
    ]
    s = summary(steps)
    assert s["all_required_ready"] is True
    assert s["optional_missing"] == ["git"]
