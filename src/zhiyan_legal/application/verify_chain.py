"""端到端法律查證鏈：查證 → 綁定 → 閘門 → 受控交付。

這是 v4.0 的「真正查證呼叫鏈」最小垂直切片，串接既有資產：

    RegulationApiAdapter（真實檢索）
        → Evidence（含原文、版本、時點）
        → ClaimEvidenceBinder（主張 ↔ 證據綁定，產生 Citation）
        → GatePipeline（九道閘門決策）
        → 結構化驗證結果（不呼叫 LLM，因為查證結果即交付）

與 dry-run／模型記憶的區別：本鏈實際呼叫查證工具、回傳來源定位與原文，
並經既有證據與交付閘門判定，不把任何模型推論當成已驗證事實。
"""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from ..domain import (
    Claim,
    ClaimKind,
    ClaimMateriality,
    ClaimStatus,
    EvidenceLevel,
    ExecutionContext,
    ExecutionStatus,
    TaskMode,
    VerificationStatus,
)
from ..domain.support import is_official_source
from ..domain.temporal import TemporalVerifier
from ..pipeline import GatePipeline
from ..tools import RegulationApiAdapter
from ..tools.base import ToolResult
from ..verification import ClaimEvidenceBinder


def fail_closed_payload(result: ToolResult) -> dict[str, Any]:
    """工具不可用或壞格式時回傳 fail-closed 結果，不偽造成功。"""

    return {
        "verified": False,
        "decision": "STOP",
        "error_message": result.error_message or "查證工具不可用",
        "evidence": [],
        "citations": [],
        "binding_failures": [],
    }


def _claim_from_evidence(evidence: Any, index: int) -> Claim:
    """以條文原文作為「法規查證」的核心命題。

    查證的語意是「這條文的現行內容為 X」。因此命題文字即條文原文，
    綁定器才能在原文中定位並判定支撐。任何改寫或推論不在本鏈範圍。
    """

    text = (evidence.original_text or "").strip()
    return Claim(
        claim_id=f"claim-{uuid4().hex[:12]}",
        text=text,
        kind=ClaimKind.LAW,
        materiality=ClaimMateriality.CORE,
        status=ClaimStatus.UNVERIFIED,
    )


def _verify_retrieved_evidence(evidence: list[Any]) -> list[Any]:
    """程式化驗證查證結果：官方來源 + 時效有效 + 有原文 → VERIFIED。

    查證（檢索）與驗證是兩個步驟：adapter 只負責取得原始資料
    （預設 UNVERIFIED），此處以確定性檢查（官方來源 host、時效、
    原文非空）將已確證的來源標為 VERIFIED，不涉及任何模型推論。
    """

    verified: list[Any] = []
    for ev in evidence:
        temporal = TemporalVerifier().verify(ev)
        if (
            is_official_source(ev)
            and temporal is VerificationStatus.VERIFIED
            and (ev.original_text or "").strip()
        ):
            ev = ev.model_copy(
                update={
                    "verification": VerificationStatus.VERIFIED,
                    "level": EvidenceLevel.VERIFIED,
                }
            )
        verified.append(ev)
    return verified


async def verify_law(
    *,
    law_name: str = "",
    pcode: str = "",
    article_no: str = "",
) -> dict[str, Any]:
    """查證單一法規條文，走完整「查證→綁定→閘門」鏈。

    ``law_name`` 或 ``pcode`` 至少一項；``article_no`` 選填。
    回傳結構化驗證結果，含決策、證據、引用與綁定失敗原因。
    """

    adapter = RegulationApiAdapter()
    result = await adapter.execute(
        "query_regulation",
        law_name=law_name,
        article_no=article_no,
        pcode=pcode,
    )

    if not result.is_usable or not result.evidence:
        return fail_closed_payload(result)

    evidence = list(result.evidence)
    if any((ev.original_text or "").strip() == "" for ev in evidence):
        # 查證到索引但沒有原文，等同無法驗證，fail-closed。
        return {
            **fail_closed_payload(result),
            "error_message": "查證結果缺少條文原文，無法綁定驗證",
        }

    evidence = _verify_retrieved_evidence(evidence)
    claims = [_claim_from_evidence(ev, i) for i, ev in enumerate(evidence)]
    binding = ClaimEvidenceBinder().bind(claims, evidence)

    context = ExecutionContext(
        execution_id=f"verify-{uuid4().hex}",
        status=ExecutionStatus.RETRIEVE,
        task_mode=TaskMode.RESEARCH,
        user_goal=f"查證法規條文：{law_name or pcode}"
        + (f" 第 {article_no} 條" if article_no else ""),
        claims=binding.claims,
        evidence=binding.evidence,
        citations=binding.citations,
    )

    pipeline_result = GatePipeline().run(context)
    meta = pipeline_result.answer_meta

    return {
        "verified": bool(meta.verified_claim_ids),
        "decision": meta.decision.value,
        "verified_claim_ids": meta.verified_claim_ids,
        "unverified_claim_ids": meta.unverified_claim_ids,
        "evidence": [ev.model_dump(mode="json") for ev in pipeline_result.context.evidence],
        "citations": [c.model_dump(mode="json") for c in pipeline_result.context.citations],
        "binding_failures": binding.failures,
        "human_review_required": meta.human_review_required,
    }


__all__ = ["verify_law", "fail_closed_payload"]
