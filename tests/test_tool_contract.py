"""工具契約測試：查證入口、Evidence 投影、fail-closed、dry-run 區分。

這些是離線單元測試（不需要正式 API 金鑰），驗證：
- 查證法條時 Evidence 必須回傳原文（original_text）與版本
- 查證入口的 JSON payload 符合契約 schema
- 工具不可用時 fail-closed（status 非 AVAILABLE、evidence 空）
- dry-run 不得被認定為已查證
"""

import asyncio
import json
import subprocess
import sys

from zhiyan_legal.domain import Evidence, EvidenceLevel, SourceType, VerificationStatus
from zhiyan_legal.application.retriever import serialize_tool_result
from zhiyan_legal.tools import JudicialApiAdapter, RegulationApiAdapter
from zhiyan_legal.tools.base import ToolCapabilityStatus


class _FakeTracker:
    """本機法規索引的讀取替身，供離線測試。"""

    _INDEX = {"C0000001": {"name": "中華民國刑法"}}
    _ARTICLES = {
        "C0000001": {
            "20240101": {
                "310": "意圖散布於眾，而指摘或傳述足以毀損他人名譽之事者，為誹謗罪。",
            }
        }
    }

    def search_law(self, keyword):
        return [
            {
                "pcode": pc,
                "name": meta["name"],
                "level": "法律",
                "modifiedDate": "",
                "abolished": False,
            }
            for pc, meta in self._INDEX.items()
            if keyword in meta["name"]
        ]

    def get_articles(self, pcode):
        return self._ARTICLES.get(pcode, {})

    def law_meta(self, pcode):
        return self._INDEX.get(pcode)


def _query_article():
    adapter = RegulationApiAdapter(tracker=_FakeTracker())
    return asyncio.run(
        adapter.execute(
            "query_regulation",
            law_name="中華民國刑法",
            article_no="310",
            pcode="C0000001",
        )
    )


def test_article_evidence_contains_original_text():
    """查證法條時，Evidence 必須回傳條文原文（original_text）與版本。"""
    result = _query_article()
    assert result.status is ToolCapabilityStatus.AVAILABLE
    assert result.is_usable
    evidence = result.evidence
    assert len(evidence) == 1
    item = evidence[0]
    assert isinstance(item, Evidence)
    assert item.original_text is not None
    assert "誹謗罪" in item.original_text
    assert item.version is not None
    assert item.source_type is SourceType.STATUTE


def test_retrieve_law_payload_schema():
    """查證入口 payload 必須符合工具契約 schema（七欄 + evidence）。"""
    payload = serialize_tool_result(_query_article())
    for key in (
        "tool_name",
        "status",
        "is_usable",
        "error_message",
        "executed_at",
        "execution_duration_ms",
        "evidence",
    ):
        assert key in payload, f"缺少 schema 欄位：{key}"
    assert payload["tool_name"] == "regulation_api"
    assert payload["status"] == "AVAILABLE"
    assert payload["is_usable"] is True
    assert payload["error_message"] is None
    assert len(payload["evidence"]) == 1
    # 序列化後可被 json 安全輸出
    json.dumps(payload, ensure_ascii=False)


def test_fail_closed_when_tool_unavailable():
    """工具不可用時必須 fail-closed：status 非 AVAILABLE、evidence 空。"""
    adapter = JudicialApiAdapter(api=None)  # api=None → capability UNAVAILABLE
    result = asyncio.run(adapter.execute("search_judgments", keyword="誹謗"))
    assert result.status is not ToolCapabilityStatus.AVAILABLE
    assert result.is_usable is False
    assert result.evidence == []
    payload = serialize_tool_result(result)
    assert payload["is_usable"] is False
    assert payload["evidence"] == []
    assert payload["status"] in {"UNAVAILABLE", "FAILED"}


def test_fail_closed_on_bad_article_payload():
    """來源回傳格式不可驗證時必須 fail-closed，不得偽造成功。"""
    adapter = RegulationApiAdapter(tracker=_FakeTracker())
    # search_law 回傳格式正確，但強迫 _call 回傳非預期結構來觸發 normalize 失敗。
    # 這裡改用一個回傳壞格式的 adapter 直接測 _normalize。
    class _BadTracker(_FakeTracker):
        def get_articles(self, pcode):
            return ["not", "a", "dict"]  # 非 {version: {artNo: content}}

    bad = RegulationApiAdapter(tracker=_BadTracker())
    result = asyncio.run(
        bad.execute("query_regulation", law_name="中華民國刑法", pcode="C0000001", article_no="")
    )
    assert result.status in {ToolCapabilityStatus.FAILED, ToolCapabilityStatus.UNAVAILABLE}
    assert result.is_usable is False
    assert result.evidence == []


def test_dry_run_cli_is_not_verification():
    """dry-run 不得被認定為已查證：dry-run 輸出不含 Evidence、不等同 --verify-law。"""
    import os

    project = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = dict(os.environ)
    env["PYTHONPATH"] = os.path.join(project, "src")

    # dry-run 應輸出「不呼叫 provider」標記，而非 Evidence JSON
    dry = subprocess.run(
        [sys.executable, "-m", "zhiyan_legal", "刑法310條", "--dry-run"],
        capture_output=True,
        text=True,
        env=env,
        cwd=project,
        timeout=60,
    )
    assert "不呼叫 provider" in dry.stdout, f"dry-run 應標示不查證，實際：{dry.stdout[:200]}"
    assert "original_text" not in dry.stdout
