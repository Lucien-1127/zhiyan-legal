"""Canonical retrieval entry point for official legal sources.

This is the single place where official legal sources are retrieved into
canonical ``Evidence``.  It reuses the existing tool adapters
(:class:`RegulationApiAdapter` / :class:`JudicialApiAdapter`); it does not
introduce a parallel evidence system.

Every entry point fails closed: a tool that is unavailable, times out, or
returns malformed data yields a payload whose ``status`` is not ``AVAILABLE``
and whose ``evidence`` is empty.  A caller must therefore never mistake a
payload for a verified result unless ``is_usable`` is true.
"""

from __future__ import annotations

from typing import Any

from ..domain import Evidence
from ..tools import JudicialApiAdapter, RegulationApiAdapter
from ..tools.base import ToolResult


def serialize_tool_result(result: ToolResult) -> dict[str, Any]:
    """Project a fail-closed ``ToolResult`` into a JSON-safe, schema-stable payload.

    The payload always contains the seven ToolResult fields (``tool_name``,
    ``status``, ``is_usable``, ``error_message``, ``executed_at``,
    ``execution_duration_ms``, ``evidence``) plus the canonical ``Evidence``
    projection of any usable normalized data.
    """

    evidence: list[dict[str, Any]] = []
    if result.is_usable and result.normalized_data is not None:
        for item in result.normalized_data:
            evidence.append(
                item.model_dump(mode="json")
                if isinstance(item, Evidence)
                else {"raw": item}
            )
    return {
        "tool_name": result.tool_name,
        "status": result.status.value,
        "is_usable": result.is_usable,
        "error_message": result.error_message,
        "executed_at": result.executed_at.isoformat(),
        "execution_duration_ms": result.execution_duration_ms,
        "evidence": evidence,
    }


async def retrieve_law_articles(
    *,
    law_name: str = "",
    pcode: str = "",
    article_no: str = "",
) -> dict[str, Any]:
    """查證法規條文，回傳結構化 ``Evidence``（來源定位、原文、版本、時點、查詢時間、查證狀態）。

    ``law_name`` 或 ``pcode`` 至少提供一項；``article_no`` 選填。
    """

    adapter = RegulationApiAdapter()
    result = await adapter.execute(
        "query_regulation",
        law_name=law_name,
        article_no=article_no,
        pcode=pcode,
    )
    return serialize_tool_result(result)


async def retrieve_judgments(keyword: str) -> dict[str, Any]:
    """查證判決（全文搜尋），回傳結構化 ``Evidence``。"""

    adapter = JudicialApiAdapter()
    result = await adapter.execute("search_judgments", keyword=keyword)
    return serialize_tool_result(result)


__all__ = [
    "serialize_tool_result",
    "retrieve_law_articles",
    "retrieve_judgments",
]
