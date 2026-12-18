"""案件管理中心（C）的倉儲層：記憶體 CRUD。

最小可用核心，供案件管理的 CLI / API 串接。目前為記憶體實作，
後續可替換為持久化儲存而不改變公開介面。
"""

from __future__ import annotations

from datetime import datetime, timezone
from threading import RLock

from ..domain.case import Case
from ..domain.case_state import FactObservation


class StaleCaseRevisionError(ValueError):
    """An assessment must be rebuilt from the current case snapshot."""


class CaseRepository:
    """案件倉儲（記憶體）。"""

    def __init__(self) -> None:
        self._cases: dict[str, Case] = {}
        self._lock = RLock()

    def create(self, case: Case) -> Case:
        """建立案件；重複 case_id 拋 ValueError。"""
        with self._lock:
            if case.case_id in self._cases:
                raise ValueError(f"案件已存在: {case.case_id}")
            self._cases[case.case_id] = case
            return case

    def get(self, case_id: str) -> Case:
        """依 case_id 取得案件；未知 id 拋 KeyError。"""
        if case_id not in self._cases:
            raise KeyError(f"未知案件: {case_id}")
        return self._cases[case_id]

    def list(self) -> list[Case]:
        """列出所有案件。"""
        return list(self._cases.values())

    def update(self, case: Case) -> Case:
        """以不可變 copy 取代既有案件；未知 id 拋 KeyError。"""
        with self._lock:
            current = self.get(case.case_id)
            if current.fact_state != case.fact_state:
                raise StaleCaseRevisionError("案件事實已變更；請以 record_fact 更新事實")
            self._cases[case.case_id] = case
            return case

    def snapshot(self, case_id: str) -> Case:
        """Capture the case before preparing an analysis, without sharing lists."""
        with self._lock:
            return self.get(case_id).model_copy(deep=True)

    def require_current(self, snapshot: Case) -> None:
        """Reject stale or deleted case snapshots, including metadata changes."""
        with self._lock:
            if self._cases.get(snapshot.case_id) != snapshot:
                raise StaleCaseRevisionError("案件內容已變更，須重新分析及查證")

    def record_fact(
        self, case_id: str, observation: FactObservation, *, expected_revision: int
    ) -> Case:
        """Append only, with an optimistic revision check under the repository lock."""
        with self._lock:
            current = self.get(case_id)
            if current.fact_state.revision != expected_revision:
                raise StaleCaseRevisionError("案件事實版本已變更")
            updated = current.model_copy(update={
                "fact_state": current.fact_state.append(observation),
                "updated_at": datetime.now(timezone.utc),
            })
            self._cases[case_id] = updated
            return updated

    def remove(self, case_id: str) -> None:
        """移除案件；未知 id 拋 KeyError。"""
        with self._lock:
            if case_id not in self._cases:
                raise KeyError(f"未知案件: {case_id}")
            del self._cases[case_id]


__all__ = ["CaseRepository", "StaleCaseRevisionError"]
