"""預算控制：免費額度／步數／時間預算（T5）。

``BudgetTracker`` 追蹤消耗，任一預算耗盡即 ``can_proceed`` 回 False，
並以 ``exhausted_reason`` 回傳具體超額原因（供 AgentLoop 加 blocker）。
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Budget:
    """預算上限；``inf`` 表示不限制。"""

    max_cost: float = float("inf")           # 免費額度（成本）
    max_steps: int = 20                      # 步數
    max_time_seconds: float = float("inf")   # 時間（秒）


class BudgetTracker:
    """追蹤成本/步數/時間消耗。"""

    def __init__(self, budget: Budget, *, clock: Callable[[], float] = time.monotonic) -> None:
        self.budget = budget
        self.cost_spent: float = 0.0
        self.steps_used: int = 0
        self._clock = clock
        self._started = clock()

    def elapsed(self) -> float:
        return self._clock() - self._started

    def can_proceed(self, tool_cost: float = 0.0) -> bool:
        """還有餘裕執行一個成本為 ``tool_cost`` 的步驟嗎？"""

        return self.exhausted_reason(tool_cost) is None

    def exhausted_reason(self, tool_cost: float = 0.0) -> str | None:
        """回傳超額原因，或 ``None`` 表示可繼續。"""

        if self.cost_spent + tool_cost > self.budget.max_cost:
            return (
                f"超出成本預算（已耗 {self.cost_spent:.2f} + "
                f"{tool_cost:.2f} > {self.budget.max_cost:.2f}）"
            )
        if self.steps_used >= self.budget.max_steps:
            return f"超出步數預算（{self.steps_used} >= {self.budget.max_steps}）"
        if self.elapsed() > self.budget.max_time_seconds:
            return f"超出時間預算（{self.elapsed():.1f}s > {self.budget.max_time_seconds:.1f}s）"
        return None

    def spend(self, cost: float = 0.0) -> None:
        """記錄一次消耗（成本 + 一步）。"""

        self.cost_spent += cost
        self.steps_used += 1


__all__ = ["Budget", "BudgetTracker"]
