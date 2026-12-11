"""案件管理中心（C）的倉儲層：記憶體 CRUD。

最小可用核心，供案件管理的 CLI / API 串接。目前為記憶體實作，
後續可替換為持久化儲存而不改變公開介面。
"""

from __future__ import annotations

from ..domain.case import Case


class CaseRepository:
    """案件倉儲（記憶體）。"""

    def __init__(self) -> None:
        self._cases: dict[str, Case] = {}

    def create(self, case: Case) -> Case:
        """建立案件；重複 case_id 拋 ValueError。"""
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
        if case.case_id not in self._cases:
            raise KeyError(f"未知案件: {case.case_id}")
        self._cases[case.case_id] = case
        return case

    def remove(self, case_id: str) -> None:
        """移除案件；未知 id 拋 KeyError。"""
        if case_id not in self._cases:
            raise KeyError(f"未知案件: {case_id}")
        del self._cases[case_id]


__all__ = ["CaseRepository"]
