"""v4.0 第一階段 BUG 修復回歸測試。

涵蓋盤點發現並已修復的缺陷：
- B1: get_recent_changes cutoff 覆寫 bug（近 N 天異動恒空）
- B4: --model 死參數（model 覆寫未貫穿 provider 邊界）
"""

from __future__ import annotations

import sqlite3

import pytest

from zhiyan_legal.providers import ProviderConfig, ProviderRequest
from zhiyan_legal.providers.adapters import _OpenAICompatibleAdapter
from zhiyan_legal.regulation_tracker import RegulationTracker


# ── B1: get_recent_changes cutoff 格式 ──────────────────────────────

def _insert_changed_history(tracker: RegulationTracker, checked_at: str) -> None:
    with sqlite3.connect(tracker.db_path) as conn:
        conn.execute(
            "INSERT INTO tracked_regulations (pcode, name, level) "
            "VALUES ('C0000001', '中華民國刑法', '法律')"
        )
        conn.execute(
            "INSERT INTO check_history "
            "(pcode, checked_at, old_version, new_version, status, summary_json) "
            "VALUES ('C0000001', ?, '20250101', '20260101', 'changed', '{}')",
            (checked_at,),
        )
        conn.commit()


def test_get_recent_changes_returns_iso_datetime_rows(tmp_path) -> None:
    """checked_at 存 ISO datetime 時，近 N 天異動必須能被查回。"""
    tracker = RegulationTracker(data_dir=str(tmp_path))
    _insert_changed_history(tracker, "2026-12-08 10:00:00")

    changes = tracker.get_recent_changes(days=7)

    assert len(changes) == 1
    assert changes[0]["pcode"] == "C0000001"
    assert changes[0]["name"] == "中華民國刑法"
    assert changes[0]["status"] == "changed"


def test_get_recent_changes_excludes_out_of_window_rows(tmp_path) -> None:
    """超出近 N 天視窗的異動不得被回傳。"""
    tracker = RegulationTracker(data_dir=str(tmp_path))
    _insert_changed_history(tracker, "2020-01-01 10:00:00")

    changes = tracker.get_recent_changes(days=7)

    assert changes == []


# ── B4: model 覆寫貫穿 provider 邊界 ────────────────────────────────

def test_provider_request_accepts_optional_model() -> None:
    request = ProviderRequest(task_id="t", instructions="i", model="gpt-5.1")
    assert request.model == "gpt-5.1"
    assert ProviderRequest(task_id="t", instructions="i").model is None


def test_adapter_payload_uses_model_override() -> None:
    config = ProviderConfig(
        name="openai",
        base_url="https://provider.example/v1",
        api_key="test-key",
        default_model="default-model",
        priority=0,
    )
    adapter = _OpenAICompatibleAdapter(config)

    overridden = adapter._payload(
        ProviderRequest(task_id="t", instructions="i", model="override-model")
    )
    assert overridden["model"] == "override-model"

    fallback = adapter._payload(ProviderRequest(task_id="t", instructions="i"))
    assert fallback["model"] == "default-model"
