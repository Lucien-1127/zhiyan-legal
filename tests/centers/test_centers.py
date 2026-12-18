"""Center 抽象 + Registry 的契約測試（Stage 2：核心架構及資料模型）。

十大中心 A–J 必須齊全、名稱正確、能力宣告誠實（已實作者有真實能力，
規劃中者明確標記 planned）、依賴驗證能偵測缺失。
"""

import pytest

from zhiyan_legal.centers import Center, CenterRegistry, build_default_centers

EXPECTED_KEYS = {
    "law-research": "法律研究中心",
    "judgment-research": "裁判書研究中心",
    "case-management": "案件管理中心",
    "document-work": "法律文件工作中心",
    "regulation-monitor": "法規監控中心",
    "research-engine": "AI 研究引擎",
    "knowledge-management": "知識管理中心",
    "system-admin": "系統管理中心",
    "web-frontend": "Web 前端及 UX/UI",
    "mobile": "Flutter 手機端",
}

# 所有中心都有至少一個已實作的能力（含 case-management 的核心模型/倉儲）。
IMPLEMENTED = set(EXPECTED_KEYS)


def test_build_default_centers_has_all_ten():
    registry = build_default_centers()
    assert set(registry.keys()) == set(EXPECTED_KEYS)


def test_center_names_match():
    registry = build_default_centers()
    for key, name in EXPECTED_KEYS.items():
        assert registry.get(key).name == name


def test_implemented_centers_declare_capabilities():
    registry = build_default_centers()
    for key in IMPLEMENTED:
        center = registry.get(key)
        assert center.capabilities(), f"{key} 未宣告任何能力"


def test_case_management_has_module_and_planned_capabilities():
    """案件管理中心核心（模型/倉儲）已實作，但完整流程仍規劃中。"""
    center = build_default_centers().get("case-management")
    kinds = {cap.kind for cap in center.capabilities()}
    assert "module" in kinds, "case-management 應有已實作的模組能力"
    assert "planned" in kinds, "case-management 應有規劃中的能力"


def test_case_management_core_is_ready():
    """案件管理中心核心模型與倉儲已實作，健康狀態應回報 ready。"""
    center = build_default_centers().get("case-management")
    assert center.status().ready is True


def test_implemented_centers_are_ready():
    """所有中心（含 case-management 核心）健康狀態皆為 ready。"""
    registry = build_default_centers()
    for key in IMPLEMENTED:
        assert registry.get(key).status().ready is True


def test_default_registry_has_no_missing_dependencies():
    registry = build_default_centers()
    assert registry.validate() == []


def test_duplicate_register_raises():
    registry = CenterRegistry()
    center = build_default_centers().get("law-research")
    registry.register(center)
    with pytest.raises(ValueError):
        registry.register(center)


def test_unknown_center_raises_key_error():
    registry = build_default_centers()
    with pytest.raises(KeyError):
        registry.get("no-such-center")


def test_dependency_validation_detects_missing():
    registry = CenterRegistry()
    registry.register(_DependentCenter())
    problems = registry.validate()
    assert problems, "應偵測到缺失依賴"
    assert any("missing-center" in p for p in problems)


class _DependentCenter(Center):
    key = "dependent"
    name = "測試中心"

    def capabilities(self):
        return []

    def dependencies(self):
        return {"missing-center"}
