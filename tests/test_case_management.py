"""案件管理中心（C）核心契約測試（Stage 5）。

Case 模型是「法律案件」的領域契約（與 agent 的 Task 模型不同）。
CaseRepository 提供記憶體 CRUD，作為案件管理中心的最小可用核心。
"""

import pytest

from zhiyan_legal.application.case_repository import CaseRepository
from zhiyan_legal.domain.case import Case, CaseStatus, CaseType


def test_case_model_holds_basic_fields():
    case = Case(
        case_id="case-001",
        title="侵權行為損害賠償",
        case_type=CaseType.CIVIL,
        parties=["張三", "李四"],
    )
    assert case.case_id == "case-001"
    assert case.title == "侵權行為損害賠償"
    assert case.case_type is CaseType.CIVIL
    assert case.parties == ["張三", "李四"]
    assert case.status is CaseStatus.OPEN
    assert case.description == ""


def test_case_model_defaults():
    case = Case(case_id="c1", title="測試案件")
    assert case.case_type is CaseType.OTHER
    assert case.status is CaseStatus.OPEN
    assert case.parties == []


def test_case_model_is_immutable():
    case = Case(case_id="case-001", title="測試", case_type=CaseType.CIVIL)
    with pytest.raises(Exception):
        case.title = "修改"  # frozen 模型不可改


def test_repository_create_and_get():
    repo = CaseRepository()
    case = Case(case_id="case-001", title="測試案件", case_type=CaseType.CRIMINAL)
    repo.create(case)
    assert repo.get("case-001") is case


def test_repository_list():
    repo = CaseRepository()
    repo.create(Case(case_id="c1", title="案件一", case_type=CaseType.CIVIL))
    repo.create(Case(case_id="c2", title="案件二", case_type=CaseType.LABOR))
    assert len(repo.list()) == 2
    assert {c.case_id for c in repo.list()} == {"c1", "c2"}


def test_repository_duplicate_create_raises():
    repo = CaseRepository()
    case = Case(case_id="c1", title="案件", case_type=CaseType.CIVIL)
    repo.create(case)
    with pytest.raises(ValueError):
        repo.create(case)


def test_repository_unknown_get_raises():
    repo = CaseRepository()
    with pytest.raises(KeyError):
        repo.get("no-such-case")


def test_repository_update_replaces_case():
    repo = CaseRepository()
    repo.create(Case(case_id="c1", title="原名", case_type=CaseType.CIVIL))
    updated = Case(case_id="c1", title="新名", case_type=CaseType.CIVIL, status=CaseStatus.CLOSED)
    repo.update(updated)
    assert repo.get("c1").title == "新名"
    assert repo.get("c1").status is CaseStatus.CLOSED


def test_repository_remove():
    repo = CaseRepository()
    repo.create(Case(case_id="c1", title="案件", case_type=CaseType.CIVIL))
    repo.remove("c1")
    assert repo.list() == []
