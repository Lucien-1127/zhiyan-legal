"""Static contract checks; not a model behavior or tokenizer benchmark."""
from pathlib import Path
import pytest

CORE = Path(__file__).resolve().parents[1] / "docs" / "10_核心控制層"
FILES = {
    "09": ("SAFETY_CHECK", "FACT_GATE", "DELIVER", "【待查】"),
    "10": ("TA_REVIEW", "CONSULTANT", "TUTOR", "【推論】"),
    "11": ("RL3", "L0.5", "缺失事實澄清", "【本段資料來源】"),
    "12": ("VERIFIED", "CROSS_REFERENCED", "USER_REPORTED", "NEED_CHECK", "HARD_FACTS", "證據不足", "manual review"),
    "13": ("核心結論", "依據", "衝突檢查", "風險與邊界", "來源", "G6"),
    "14": ("QC", "93_冒煙測試", "94_匯出對照"),
    "15": ("ESSAY_TEST", "PROMPT_ENGINEER", "LEGAL_WRITER", "TA_REVIEW", "SAFETY"),
    "17": ("TYPE-S", "goal/context/toolsets", "sequential fallback"),
}

@pytest.mark.parametrize("prefix,required", FILES.items())
def test_core_prompt_contract(prefix, required):
    matches = list(CORE.glob(f"{prefix}_*.md"))
    assert len(matches) == 1
    text = matches[0].read_text(encoding="utf-8")
    assert "Taiwan Traditional Chinese (zh-TW)" in text
    assert text.startswith("---\n")
    assert text.count("---") >= 2
    for marker in required:
        assert marker in text
