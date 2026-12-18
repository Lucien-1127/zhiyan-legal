"""CenterRegistry：十大功能域中心的註冊表。

負責註冊、查詢、依賴完整性驗證。與 ``ProviderRegistry``（模型供應商鏈）
不同，這是「功能域中心」的登錄層，供系統管理中心查詢整體架構。
"""

from __future__ import annotations

from .base import Center


class CenterRegistry:
    """中心註冊表。"""

    def __init__(self) -> None:
        self._centers: dict[str, Center] = {}

    def register(self, center: Center) -> None:
        """註冊一個中心；重複 key 拋 ValueError。"""
        if center.key in self._centers:
            raise ValueError(f"重複註冊中心: {center.key}")
        self._centers[center.key] = center

    def get(self, key: str) -> Center:
        """依 key 取得中心；未知 key 拋 KeyError。"""
        if key not in self._centers:
            raise KeyError(f"未知中心: {key}")
        return self._centers[key]

    def keys(self) -> list[str]:
        """回傳所有中心 key（排序）。"""
        return sorted(self._centers)

    def all(self) -> list[Center]:
        """回傳所有中心（依 key 排序）。"""
        return [self._centers[key] for key in self.keys()]

    def validate(self) -> list[str]:
        """驗證依賴完整性，回傳問題清單（空清單 = 全部通過）。"""
        problems: list[str] = []
        known = set(self._centers)
        for center in self.all():
            missing = center.dependencies() - known
            if missing:
                problems.append(
                    f"{center.key} 依賴缺失中心: {sorted(missing)}"
                )
        return problems


__all__ = ["CenterRegistry"]
