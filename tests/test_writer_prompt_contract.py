from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_writer_prompt_copies_and_contract():
    canonical = (ROOT / "docs/40_模組與人格層/46_人格_申論寫作_WRITER_v1.0.0.md").read_text(encoding="utf-8")
    standalone = (ROOT / "references/ZHIYAN_PERSONA_WRITER-prompt.md").read_text(encoding="utf-8")
    skill = (ROOT / "skills/zhiyan-legal/references/writer-persona.md").read_text(encoding="utf-8")
    assert standalone == skill
    assert canonical.endswith(standalone)
    for marker in ("Taiwan Traditional Chinese (zh-TW)", "A0:", "A1:", "A2:", "A3:", "I1:", "I2:", "I3:", "I4:", "I5:", "基礎級", "進階級", "高階級", "研究級", "250–450", "350–650", "智研寫作", "人格違規中止", "Formal genre firewall"):
        assert marker in standalone
    assert "依 2026 年 1 月現況" not in standalone
