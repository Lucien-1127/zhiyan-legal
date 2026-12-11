"""端到端法律查證鏈測試：查證 → 驗證 → 綁定 → 閘門 → 受控交付。"""

from __future__ import annotations

import asyncio

from zhiyan_legal.application.verify_chain import verify_law


def _run(coro):
    return asyncio.run(coro)


def test_verify_law_delivers_verified_evidence() -> None:
    """查證到官方來源現行條文時，鏈必須走到 DELIVER 且 verified。"""
    payload = _run(verify_law(pcode="C0000001", article_no="310"))

    assert payload["verified"] is True
    assert payload["decision"] == "DELIVER"
    assert payload["verified_claim_ids"], "應有已驗證的核心命題"
    assert len(payload["evidence"]) == 1
    assert len(payload["citations"]) == 1
    assert payload["binding_failures"] == []


def test_verify_law_fail_closed_on_unresolvable_name() -> None:
    """法規名稱無法唯一解析時，必須 fail-closed 回 STOP，不偽造成功。"""
    payload = _run(verify_law(law_name="不存在的法規名稱XYZ"))

    assert payload["verified"] is False
    assert payload["decision"] == "STOP"
    assert payload["evidence"] == []


def test_verify_law_fail_closed_on_missing_article() -> None:
    """查詢不存在的條號時不得回傳偽造的 Evidence。"""
    payload = _run(verify_law(pcode="C0000001", article_no="99999"))

    assert payload["verified"] is False
    assert payload["decision"] == "STOP"
