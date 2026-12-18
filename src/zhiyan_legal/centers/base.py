"""Center 抽象：十大功能域中心的統一契約。

中心是「組織抽象」，不是「管線階段」。底層模組（domain / pipeline /
providers / tools / graphrag …）照舊運作，中心只負責宣告能力、依賴與
健康狀態，供系統管理中心（system-admin）統一查詢與驗收。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True)
class Capability:
    """單一能力的誠實宣告。

    ``kind`` 取值：
      - ``cli``    命令列命令（如 ``zhiyan-legal``）
      - ``api``    HTTP API 端點（如 ``POST /api/chat``）
      - ``module`` Python 模組（如 ``zhiyan_legal.engine``）
      - ``web``    前端靜態資源（如 ``frontend/index.html``）
      - ``mobile`` 手機端資源（如 ``law_monitor_app/``）
      - ``planned`` 規劃中、尚未實作（不得標記為可用）
    """

    name: str
    kind: str
    description: str
    entrypoint: str = ""


@dataclass(frozen=True)
class CenterStatus:
    """中心健康狀態。"""

    key: str
    name: str
    ready: bool
    detail: str = ""


class Center(ABC):
    """功能域中心基底類別。

    子類必須設定 ``key``（唯一識別鍵）與 ``name``（中文名稱），並實作
    ``capabilities()`` 回傳能力清單。可選擇性覆寫 ``dependencies()`` 與
    ``status()``。
    """

    key: ClassVar[str]
    name: ClassVar[str]

    @abstractmethod
    def capabilities(self) -> list[Capability]:
        """回傳此中心公開的能力清單。"""

    def dependencies(self) -> set[str]:
        """回傳此中心依賴的其他中心 key。預設無依賴。"""
        return set()

    def status(self) -> CenterStatus:
        """回報健康狀態。預設 ready，子類可覆寫做實際檢查。"""
        return CenterStatus(key=self.key, name=self.name, ready=True, detail="ok")

    def __repr__(self) -> str:
        return f"<Center {self.key}: {self.name}>"


__all__ = ["Capability", "CenterStatus", "Center"]
