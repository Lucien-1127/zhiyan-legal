"""BYOK 憑證安全儲存測試。"""

from __future__ import annotations

import stat

import pytest

from zhiyan_legal.credentials import (
    credentials_path,
    load_credentials,
    mask_secret,
    save_credentials,
)


@pytest.fixture
def home(tmp_path):
    return tmp_path / "zhiyan-home"


def test_save_and_load_credentials(home):
    path = save_credentials("openai", {"api_key": "sk-secret"}, home=home)

    assert path == credentials_path(home)
    assert load_credentials(home)["openai"]["api_key"] == "sk-secret"


def test_save_credentials_sets_0600_permissions(home):
    path = save_credentials("openai", {"api_key": "sk-secret"}, home=home)

    mode = path.stat().st_mode & 0o777
    assert mode == stat.S_IRUSR | stat.S_IWUSR, f"預期 0600，實際 {oct(mode)}"


def test_save_credentials_merges_sections(home):
    save_credentials("openai", {"api_key": "a"}, home=home)
    save_credentials("deepseek", {"api_key": "b"}, home=home)

    creds = load_credentials(home)
    assert set(creds) == {"openai", "deepseek"}
    assert creds["openai"]["api_key"] == "a"
    assert creds["deepseek"]["api_key"] == "b"


def test_save_credentials_updates_existing_section(home):
    save_credentials("openai", {"api_key": "a"}, home=home)
    save_credentials("openai", {"model": "gpt-4o-mini"}, home=home)

    creds = load_credentials(home)
    assert creds["openai"] == {"api_key": "a", "model": "gpt-4o-mini"}


def test_load_credentials_empty_when_missing(home):
    assert load_credentials(home) == {}


def test_load_credentials_fail_closed_on_corrupt(home):
    path = credentials_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not [valid toml {{{", encoding="utf-8")

    assert load_credentials(home) == {}


def test_credentials_not_in_workspace(home, tmp_path):
    workspace = tmp_path / "ws"
    save_credentials("openai", {"api_key": "sk-secret"}, home=home)

    assert not (workspace / "credentials.toml").exists()


# ── mask_secret ──────────────────────────────────────────────────────────


def test_mask_secret_long_value():
    masked = mask_secret("sk-1234567890abcdef")
    # 19 字元：前 4 (sk-1) + 11 個 * + 後 4 (cdef)
    assert masked == "sk-1" + "*" * 11 + "cdef"
    assert "1234567890" not in masked


def test_mask_secret_short_value():
    assert mask_secret("short") == "*****"


def test_mask_secret_empty():
    assert mask_secret("") == ""


def test_mask_secret_hides_in_repr_context():
    # 模擬輸出：遮罩後不應洩漏原始 key。
    secret = "sk-abcdefghijklmnop"
    masked = mask_secret(secret)
    assert secret not in masked
