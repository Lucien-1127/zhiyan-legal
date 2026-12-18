"""互動式 Agent CLI 測試：規則解析 + 信心指標。"""

from __future__ import annotations

from zhiyan_legal.application.agent_cli import (
    _confidence,
    _print_verification,
    parse_verification,
)


def test_parse_verification_with_pcode_and_article():
    target = parse_verification("查證 C0000001 第310條")
    assert target is not None
    assert target.pcode == "C0000001"
    assert target.article_no == "310"


def test_parse_verification_without_pcode_returns_none():
    # 「刑法」不是 pcode，需 provider 做自然語言理解
    assert parse_verification("查證刑法第310條") is None
    assert parse_verification("你好") is None
    assert parse_verification("公然侮辱罪構成要件？") is None


def test_parse_verification_article_without_pcode():
    assert parse_verification("第310條") is None


# ── 信心指標（Hermes 風格）─────────────────────────────────────────────


def test_confidence_high():
    assert _confidence({"verified": True, "human_review_required": False}) == "✅ 信心：高"


def test_confidence_medium():
    assert _confidence({"verified": True, "human_review_required": True}) == "⚠️ 信心：中"


def test_confidence_low():
    assert _confidence({"verified": False}) == "❌ 信心：低"


# ── 回報格式化 ──────────────────────────────────────────────────────────


def test_print_verification_success(capsys):
    payload = {
        "verified": True,
        "human_review_required": False,
        "decision": "DELIVER",
        "evidence": [
            {
                "locator": "https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=C0000001&flno=310",
                "original_text": "意圖散布於眾，而指摘或傳述足以毀損他人名譽之事者…",
            }
        ],
    }
    _print_verification(payload)
    out = capsys.readouterr().out
    assert "✅ 信心：高" in out
    assert "flno=310" in out
    assert "意圖散布於眾" in out


def test_print_verification_failure(capsys):
    payload = {"verified": False, "error_message": "法規名稱無法唯一解析"}
    _print_verification(payload)
    out = capsys.readouterr().out
    assert "❌ 信心：低" in out
    assert "法規名稱無法唯一解析" in out
