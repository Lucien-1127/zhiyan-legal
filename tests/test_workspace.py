"""工作區系統測試：對應 ROADMAP T1 四條驗收標準。"""

from __future__ import annotations

import shutil
import subprocess

import pytest

from zhiyan_legal import workspace as ws


@pytest.fixture
def home(tmp_path):
    """全域設定根目錄（隔離，避免污染真實 ~/.config/zhiyan）。"""

    return tmp_path / "zhiyan-home"


# ── 驗收標準 1：init --dir <空目錄> 建立目錄結構 ──────────────────────


def test_init_creates_directory_structure(home, tmp_path):
    target = tmp_path / "empty-ws"
    result = ws.init_workspace(target, home=home)

    assert result.path == target.resolve()
    assert "config.toml" in result.created
    assert ".gitignore" in result.created
    for sub in ws.WORKSPACE_DIRS:
        assert (target / sub).is_dir(), f"缺目錄 {sub}"


def test_init_reports_created_list(home, tmp_path):
    target = tmp_path / "ws2"
    result = ws.init_workspace(target, home=home)

    assert set(result.created) == set(ws.WORKSPACE_DIRS) | {
        ws.CONFIG_FILENAME,
        ws.GITIGNORE_FILENAME,
    }


# ── 驗收標準 2：冪等，重複 init 不覆蓋 config.toml ────────────────────


def test_init_is_idempotent(home, tmp_path):
    target = tmp_path / "ws3"
    first = ws.init_workspace(target, home=home)

    # 使用者修改 config.toml（模擬既有資料）
    config_path = target / ws.CONFIG_FILENAME
    custom = '[workspace]\nname = "custom"\n[provider]\nmodel = "custom-model"\n'
    config_path.write_text(custom, encoding="utf-8")
    checksum_before = ws.config_checksum(target)

    second = ws.init_workspace(target, home=home)

    assert second.config_untouched is True
    assert second.created == (), "重複 init 不應再建立任何項目"
    assert ws.config_checksum(target) == checksum_before
    assert config_path.read_text(encoding="utf-8") == custom


# ── 驗收標準 3：workspace list/switch 切換後 config 隨工作區變化 ──────


def _set_model(ws_path, model):
    config_path = ws_path / ws.CONFIG_FILENAME
    text = config_path.read_text(encoding="utf-8")
    # 簡化：直接重寫一個含 model 的 config
    config_path.write_text(
        f'[workspace]\nname = "x"\n[provider]\nmodel = "{model}"\n',
        encoding="utf-8",
    )


def test_switch_changes_active_config(home, tmp_path):
    a = tmp_path / "ws-a"
    b = tmp_path / "ws-b"
    ws.init_workspace(a, name="alpha", home=home)
    ws.init_workspace(b, name="beta", home=home)

    _set_model(a, "model-alpha")
    _set_model(b, "model-beta")

    ws.switch_workspace("alpha", home=home)
    assert ws.current_workspace(home=home).name == "alpha"
    assert ws.read_workspace_config(a)["provider"]["model"] == "model-alpha"

    ws.switch_workspace("beta", home=home)
    assert ws.current_workspace(home=home).name == "beta"
    assert ws.read_workspace_config(b)["provider"]["model"] == "model-beta"


def test_switch_unknown_raises(home):
    with pytest.raises(ValueError):
        ws.switch_workspace("does-not-exist", home=home)


def test_list_workspaces(home, tmp_path):
    ws.init_workspace(tmp_path / "a", name="alpha", home=home)
    ws.init_workspace(tmp_path / "b", name="beta", home=home)

    names = {r.name for r in ws.list_workspaces(home=home)}
    assert names == {"alpha", "beta"}


# ── 驗收標準 4：API key 不落工作區、不入 git ─────────────────────────


def test_credentials_not_in_workspace(home, tmp_path):
    target = tmp_path / "ws4"
    ws.init_workspace(target, home=home)

    assert not (target / ws.CREDENTIALS_FILENAME).exists(), (
        "憑證不得落工作區"
    )
    config_text = (target / ws.CONFIG_FILENAME).read_text(encoding="utf-8")
    assert "api_key" not in config_text.lower()
    assert "token" not in config_text.lower()


def test_gitignore_covers_sensitive_dirs(home, tmp_path):
    target = tmp_path / "ws5"
    ws.init_workspace(target, home=home)

    gitignore = (target / ws.GITIGNORE_FILENAME).read_text(encoding="utf-8")
    for sub in ("memory", "sessions", "cases", "data"):
        assert sub in gitignore, f".gitignore 缺敏感目錄 {sub}"


@pytest.mark.skipif(shutil.which("git") is None, reason="git 不可用")
def test_git_status_tracks_no_secrets(home, tmp_path):
    """在 init 後的工作區初始化 git，確認無 API key 檔案被追蹤。"""

    target = tmp_path / "ws6"
    ws.init_workspace(target, home=home)
    env = {"GIT_CONFIG_NOSYSTEM": "1"}
    subprocess.run(["git", "init", "-q", str(target)], check=True, env=env)
    subprocess.run(
        ["git", "-C", str(target), "add", "-A"], check=True, env=env
    )
    tracked = subprocess.run(
        ["git", "-C", str(target), "ls-files"],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    ).stdout.split()

    # 敏感目錄不應被追蹤（.gitignore 已忽略），且無 credentials 檔。
    for path in tracked:
        assert ws.CREDENTIALS_FILENAME not in path
        assert not path.startswith("memory/")
        assert not path.startswith("sessions/")
        assert not path.startswith("cases/")
        assert not path.startswith("data/")
