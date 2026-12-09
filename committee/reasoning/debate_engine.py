"""辨論引擎 — 跨模型辨論編排。
從 committee_core/reasoning/debate_engine.py 搬入（v3.9.5）
"""


class DebateEngine:
    """跨模型辨論引擎，不依賴任何領域知識。"""

    def __init__(self, models):
        self.models = models

    def orchestrate_debate(self, claim):
        """跨模型辯論邏輯—尚未實作。

        此為 legacy 佔位，實際多模型合議請改用
        ``src/zhiyan_legal/committee`` 的 ``CommitteeEngine`` 與
        ``ConsensusEvaluator``（已實作，且保守：模型投票永不成證據）。
        """
        raise NotImplementedError(
            "orchestrate_debate 尚未實作；請改用 CommitteeEngine/ConsensusEvaluator"
        )
