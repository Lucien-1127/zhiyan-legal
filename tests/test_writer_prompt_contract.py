from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_writer_prompt_copies_and_contract():
    canonical = (ROOT / "docs/40_模組與人格層/46_人格_申論寫作_WRITER_v1.0.0.md").read_text(encoding="utf-8")
    standalone = (ROOT / "references/ZHIYAN_PERSONA_WRITER-prompt.md").read_text(encoding="utf-8")
    skill = (ROOT / "skills/zhiyan-legal/references/writer-persona.md").read_text(encoding="utf-8")
    assert standalone == skill
    assert canonical.endswith(standalone)
    for marker in ("Taiwan Traditional Chinese (zh-TW)", "A0:", "A1:", "A2:", "A3:", "I1:", "I2:", "I3:", "I4:", "I5:", "基礎級", "進階級", "高階級", "研究級", "250–450", "350–650", "clean essay boundary", "人格違規中止", "Formal genre firewall"):
        assert marker in standalone
    assert "依 2026 年 1 月現況" not in standalone


def test_writer_v13_substantive_contract_and_fixtures():
    import json
    text = (ROOT / "references/ZHIYAN_PERSONA_WRITER-prompt.md").read_text(encoding="utf-8")
    for marker in ("v1.5.0", "Doctrine:", "Subsumption:", "Legal effects:", "Proof and procedure:", "Citation closure is mandatory", "No fixed transition quota", "paragraph information gain"):
        assert marker in text
    assert "at least 4 natural transitions" not in text
    assert "at least 5" not in text
    ta = (ROOT / "docs/40_模組與人格層/51_人格_助教批改_v1.2.0.md").read_text(encoding="utf-8")
    for marker in ("citation closure", "20/15/25/15/15/10", "20/10/25/20/15/10", "20/20/20/15/10/15", "do not deduct twice"):
        assert marker in ta
    cases = json.loads((ROOT / "benchmark/writer-regression-v1.3.json").read_text(encoding="utf-8"))
    assert cases["status"] == "NOT_RUN"
    assert {c["id"] for c in cases["cases"]} == {"WR-001", "WR-002", "WR-003", "WR-004"}
    assert {c["id"] for c in cases["cases"][0]["criteria"]} == {"CITATION", "DOCTRINE", "SUBSUMPTION", "EFFECT", "PROOF", "STRUCTURE"}


def test_writer_v14_citation_presentation_contract():
    import json
    text = (ROOT / "references/ZHIYAN_PERSONA_WRITER-prompt.md").read_text(encoding="utf-8")
    for marker in ("natural legal citation", "Default exam copy contains no numbered research markers", "presentation rule, not an evidence exemption", "Citation closure is mandatory", "separate, clearly labeled verification annex"):
        assert marker in text
    for path in ("docs/20_模式與引用層/30_引用政策_CITATION_POLICY_v2.0.0.md", "skills/zhiyan-legal/references/citation-policy.md"):
        assert "This exception affects presentation only" in (ROOT / path).read_text(encoding="utf-8")
    fixture = json.loads((ROOT / "benchmark/writer-regression-v1.4.json").read_text(encoding="utf-8"))
    assert fixture["status"] == "NOT_RUN"
    assert len(fixture["cases"]) == 4


def test_writer_v15_clean_output_contract():
    text = (ROOT / "references/ZHIYAN_PERSONA_WRITER-prompt.md").read_text(encoding="utf-8")
    for marker in ("Default final exam deliverable", "No watermarks", "Do not print a level-confirmation line", "as many logical paragraphs as needed", "Never describe writer self-checks as independent acceptance", "distinct claims or remedies", "actual article/paragraph/item/subitem locator"):
        assert marker in text
    assert "真理法律系" not in text
    assert "智研寫作" not in text
