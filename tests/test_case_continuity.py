"""Synthetic, privacy-preserving multi-turn case regression tests."""

import pytest
from unittest.mock import AsyncMock

from zhiyan_legal.application.case_repository import CaseRepository, StaleCaseRevisionError
from zhiyan_legal.application.engine import ZhiyanApplicationEngine
from zhiyan_legal.domain import ExecutionContext
from zhiyan_legal.domain.case import Case
from zhiyan_legal.domain.case_state import CaseFactState, FactObservation, FactSource
from zhiyan_legal.pipeline.gates import FactsGate
from zhiyan_legal.router import route


def observation(key, value, source=FactSource.USER_REPORTED, **kwargs):
    return FactObservation(key=key, value=value, source=source, locator="synthetic-fixture", **kwargs)


def repository():
    repo = CaseRepository()
    repo.create(Case(case_id="synthetic-1", title="Synthetic civil dispute"))
    return repo


def record(repo, item, revision):
    return repo.record_fact("synthetic-1", item, expected_revision=revision)


def test_conflicting_document_and_report_are_retained_until_explicit_correction():
    state = CaseFactState().append(observation("document", "receipt"))
    state = state.append(observation("document", "settlement", FactSource.DOCUMENT_OBSERVED))
    assert state.revision == 2
    assert state.conflicts() == ("document",)
    corrected = state.append(observation(
        "document", "settlement", FactSource.DOCUMENT_OBSERVED,
        supersedes=(1,), correction_reason="title re-read",
    ))
    assert corrected.conflicts() == ()
    assert len(corrected.observations) == 3
    assert set(corrected.active()) == {2, 3}
    assert state.conflicts() == ("document",)
    assert CaseFactState.model_validate_json(corrected.model_dump_json()) == corrected


def test_correction_cannot_silently_remove_unrelated_fact():
    state = CaseFactState().append(observation("vehicle", "motorcycle"))
    with pytest.raises(ValueError, match="same fact"):
        state.append(observation("payer", "A", supersedes=(1,), correction_reason="wrong key"))
    with pytest.raises(ValueError, match="require a reason"):
        observation("vehicle", "car", supersedes=(1,))
    with pytest.raises(ValueError, match="active revision"):
        state.append(observation("vehicle", "car", supersedes=(99,), correction_reason="unknown"))
    assert state.revision == 1


def test_reported_authority_opinion_is_not_formal_record():
    state = CaseFactState().append(observation(
        "liability", "other driver at fault", FactSource.AUTHORITY_REPORTED,
    ))
    assert state.active()[1].source is FactSource.AUTHORITY_REPORTED
    assert "verified" not in state.active()[1].model_dump()


def test_revision_rejects_stale_update_and_old_metadata_save():
    repo = repository()
    old = repo.snapshot("synthetic-1")
    record(repo, observation("vehicle", "car"), 0)
    with pytest.raises(StaleCaseRevisionError):
        record(repo, observation("budget", "no additional installments"), 0)
    with pytest.raises(StaleCaseRevisionError):
        repo.update(old.model_copy(update={"title": "stale title"}))
    with pytest.raises(StaleCaseRevisionError):
        repo.require_current(old)
    assert repo.get("synthetic-1").fact_state.revision == 1


def test_snapshot_isolation_and_case_scoping():
    repo = repository()
    repo.create(Case(case_id="other", title="Other"))
    record(repo, observation("vehicle", "car"), 0)
    snap = repo.snapshot("synthetic-1")
    snap.parties.append("not persisted")
    assert repo.get("synthetic-1").parties == []
    assert repo.get("other").fact_state.revision == 0
    with pytest.raises(StaleCaseRevisionError):
        repo.require_current(snap)


def test_new_rights_and_constraints_also_invalidate_previous_analysis():
    repo = repository()
    record(repo, observation("settlement_balance", "9000"), 0)
    before = repo.snapshot("synthetic-1")
    record(repo, observation("own_damage_estimate", "42000"), 1)
    with pytest.raises(StaleCaseRevisionError):
        repo.require_current(before)
    before = repo.snapshot("synthetic-1")
    record(repo, observation("payment_capacity", "no new installments"), 2)
    with pytest.raises(StaleCaseRevisionError):
        repo.require_current(before)


@pytest.mark.asyncio
async def test_stale_case_never_calls_engine():
    repo = repository()
    snap = repo.snapshot("synthetic-1")
    record(repo, observation("vehicle", "car"), 0)
    engine = ZhiyanApplicationEngine.__new__(ZhiyanApplicationEngine)
    engine.execute = AsyncMock()
    with pytest.raises(StaleCaseRevisionError):
        await engine.execute_case(repo, snap, ExecutionContext(execution_id="e1", user_goal="review"))
    engine.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_conflicts_flow_to_existing_fact_gate_without_promoting_observations():
    repo = repository()
    record(repo, observation("document", "receipt"), 0)
    record(repo, observation("document", "settlement", FactSource.DOCUMENT_OBSERVED), 1)
    engine = ZhiyanApplicationEngine.__new__(ZhiyanApplicationEngine)
    engine.execute = AsyncMock(return_value=("context", "meta", "controlled"))
    ctx = ExecutionContext(execution_id="e1", user_goal="review", known_facts=["one"])
    result = await engine.execute_case(repo, repo.snapshot("synthetic-1"), ctx)
    prepared = engine.execute.await_args.args[0]
    assert result == ("context", "meta", "controlled")
    assert prepared.known_facts == ["one"]
    assert prepared.claims == []
    assert prepared.citations == []
    assert "user_reported" in prepared.user_goal
    assert "document_observed" in prepared.user_goal
    assert not FactsGate().evaluate(prepared).passed
    assert ctx.missing_facts == []


@pytest.mark.asyncio
async def test_change_during_execution_discards_result():
    repo = repository()
    snap = repo.snapshot("synthetic-1")
    engine = ZhiyanApplicationEngine.__new__(ZhiyanApplicationEngine)

    async def run(context, **kwargs):
        record(repo, observation("new_damage", "42000"), 0)
        return ("context", "meta", "obsolete result")

    engine.execute = AsyncMock(side_effect=run)
    with pytest.raises(StaleCaseRevisionError):
        await engine.execute_case(repo, snap, ExecutionContext(execution_id="e1", user_goal="review"))


def test_real_conditional_query_is_not_simulation():
    assert route("如果收到行政罰單，我該怎麼辦？") == "CONSULTANT"
    assert route("如果收到罰單，幫我查資料") == "RESEARCH"
    assert route("如果對方威脅我，該怎麼辦？") == "SAFETY"
    assert route("模擬訴訟案件的走向") == "SIMULATION"
