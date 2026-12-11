"""
智研 SaaS 版 — FastAPI 後端主程式 (v2.0)

提供 REST API 給前端聊天 UI 呼叫，串接 zhiyan-legal 法律引擎。

v2.0 改善：
  - Request ID middleware（除錯追蹤）
  - Rate limiting（slowapi）
  - 相依注入（取代全域變數）
  - 結構化錯誤回應
  - 同步非同步生命週期管理
  - 超時 + retry 引擎
"""

from __future__ import annotations

import os
import uuid
import time
import asyncio
import logging
from collections import Counter
from pathlib import Path
from contextlib import asynccontextmanager
from threading import Lock
from typing import Any

from dotenv import load_dotenv
load_dotenv()  # 載入 .env（含 ZHIYAN_API_KEY）

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from zhiyan_legal.application import ZhiyanApplicationEngine
from zhiyan_legal.centers import build_default_centers
from zhiyan_legal.domain import (
    AnswerMeta, ClaimMateriality, DeliveryDecision, ExecutionContext, TaskMode, VerificationStatus,
)
from zhiyan_legal.pipeline.gates import applicable_dates
from zhiyan_legal.providers import ProviderError
from zhiyan_legal.domain.support import assess_support, matches_citation

# ─── 設定 ────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)-16s | %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"
DOCS_DIR = PROJECT_ROOT / "docs"

# Rate limiter
_RATE_LIMIT = os.getenv("ZHIYAN_RATE_LIMIT", "30/minute")
limiter = Limiter(key_func=get_remote_address)


# ─── Pydantic 模型 ──────────────────────────────────────

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=10000, description="使用者輸入")
    model: str | None = None
    temperature: float = Field(default=0.3, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, ge=1, le=16384)
    task: str = Field(default="QC", description="application engine task mode")
    conversation_history: list[dict[str, str]] = Field(default_factory=list)
    use_judgments: bool = Field(
        default=False,
        description="以本地判決庫建立可核對的研究引註；僅支援 RESEARCH task",
    )
    judgment_top_k: int = Field(default=5, ge=1, le=8)
    judgment_jid: str = Field(default="", max_length=300)
    judgment_year: str = Field(default="", max_length=10)


class ChatResponse(BaseModel):
    content: str
    model: str
    mode: str
    tokens_in: int
    tokens_out: int
    mode_label: str
    request_id: str = ""
    decision: str
    answer_meta: dict
    citations: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None


class StatusResponse(BaseModel):
    status: str
    version: str
    docs_loaded: int
    docs_dir: str
    model: str
    engine_ready: bool
    pool_limits: dict | None = None


class ErrorResponse(BaseModel):
    error: str
    detail: str
    request_id: str = ""


class JudgmentSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=5000, description="判決檢索問題")
    top_k: int = Field(default=8, ge=1, le=50)
    jid: str = Field(default="", max_length=300)
    year: str = Field(default="", max_length=10)


# ─── 引擎相依注入 ──────────────────────────────────────

_engine: ZhiyanApplicationEngine | None = None
_judgment_index: Any = None
_judgment_index_lock = Lock()
_judgment_index_closing = False


def get_engine() -> ZhiyanApplicationEngine:
    """取得引擎實例（相依注入）"""
    assert _engine is not None, "Engine not initialized"
    return _engine


# ─── 生命週期 ──────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """啟動/關閉：引擎初始化 + 資源釋放"""
    global _engine, _judgment_index, _judgment_index_closing

    logger.info("🚀 智研 SaaS 版 v2.0 啟動中...")
    _engine = ZhiyanApplicationEngine()
    with _judgment_index_lock:
        _judgment_index_closing = False
    logger.info("✅ application engine 就緒 | providers=%d", len(_engine.registry))

    try:
        yield
    finally:
        # Detach the singleton while holding the same lock used for lazy
        # initialization. New requests cannot recreate it during shutdown.
        _engine = None
        with _judgment_index_lock:
            _judgment_index_closing = True
            judgment_index = _judgment_index
            _judgment_index = None
        try:
            if judgment_index is not None:
                judgment_index.close()
        finally:
            logger.info("🛑 智研 SaaS 版已關閉")


# ─── FastAPI 實例 ──────────────────────────────────────

app = FastAPI(
    title="智研 AI 法律系統 · SaaS 版",
    description="台灣法律 AI 研究助手 — 5 層架構、強制引用、安全優先",
    version="2.0.0",
    lifespan=lifespan,
)

# ─── Middleware 堆疊 ────────────────────────────────────

# 1. Rate limit handler
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# 2. CORS（可透過環境變數限制）
_cors_origins = [origin.strip() for origin in os.getenv("ZHIYAN_CORS_ORIGINS", "").split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=bool(_cors_origins) and "*" not in _cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 3. Trusted hosts（生產用）
_trusted_hosts = os.getenv("ZHIYAN_TRUSTED_HOSTS", "")
if _trusted_hosts:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=_trusted_hosts.split(","),
    )


# 4. Request ID middleware（自訂）
@app.middleware("http")
async def add_request_id(request: Request, call_next):
    """為每個請求附加唯一 request_id 供除錯"""
    rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    request.state.request_id = rid

    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception as e:
        logger.error("[%s] 未處理例外 (%s)", rid, type(e).__name__)
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(
                error="internal_error",
                detail="伺服器內部錯誤",
                request_id=rid,
            ).model_dump(),
        )

    elapsed = time.perf_counter() - start
    response.headers["X-Request-ID"] = rid
    response.headers["X-Processing-Time-ms"] = str(round(elapsed * 1000, 1))

    # 慢請求警告
    if elapsed > 10:
        logger.warning("[%s] 慢請求: %.1fs | %s %s",
                       rid, elapsed, request.method, request.url.path)

    return response


# 5. Structured error handler
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """統一錯誤回應格式"""
    rid = getattr(request.state, "request_id", "")
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error="http_error",
            detail=exc.detail,
            request_id=rid,
        ).model_dump(),
        headers=exc.headers or {},
    )


# ─── API 路由 ──────────────────────────────────────────

@app.get("/api/status", response_model=StatusResponse)
@limiter.limit(_RATE_LIMIT)
async def get_status(request: Request):
    """系統狀態檢查"""
    engine = get_engine()
    return StatusResponse(
        status="ok" if len(engine.registry) else "degraded",
        version="2.0.0",
        docs_loaded=0,
        docs_dir=str(DOCS_DIR),
        model=(engine.registry.providers[0].default_model if len(engine.registry) else "canonical-application-engine"),
        engine_ready=True,
        pool_limits=None,
    )


def get_judgment_index():
    """延遲載入本地判決向量庫，避免一般聊天啟動時載入嵌入模型。"""
    global _judgment_index
    with _judgment_index_lock:
        if _judgment_index_closing:
            raise RuntimeError("判決向量庫正在關閉")
        if _judgment_index is None:
            from zhiyan_legal.judgment_rag import index_from_env

            _judgment_index = index_from_env()
        return _judgment_index


@app.get("/api/judgments/status")
@limiter.limit(_RATE_LIMIT)
def get_judgment_status(request: Request):
    """回傳本地判決 manifest 與 Qdrant 狀態。"""
    try:
        return get_judgment_index().status()
    except Exception as exc:
        logger.warning("判決向量庫狀態讀取失敗 (%s)", type(exc).__name__)
        raise HTTPException(status_code=503, detail="判決向量庫未就緒") from exc


def _search_judgments(query: str, top_k: int, *, jid: str = "", year: str = "") -> list[dict] | None:
    try:
        return get_judgment_index().search(query, top_k, jid=jid, year=year)
    except Exception as exc:
        logger.warning("判決檢索失敗 (%s)", type(exc).__name__)
        return None


@app.post("/api/judgments/search")
@limiter.limit(_RATE_LIMIT)
def search_local_judgments(request: Request, body: JudgmentSearchRequest):
    """以本地判決向量庫檢索，回傳可供引用的 metadata 與原文切片。"""
    results = _search_judgments(body.query, body.top_k, jid=body.jid, year=body.year)
    if results is None:
        raise HTTPException(status_code=503, detail="判決向量庫未就緒")
    return {"query": body.query, "results": results}


@app.post("/api/chat", response_model=ChatResponse)
@limiter.limit(_RATE_LIMIT)
async def chat(request: Request, body: ChatRequest):
    """法律 AI 對話 — 傳送問題，取得法律分析回應"""
    rid = request.state.request_id
    context = None
    if body.use_judgments:
        if body.task.strip().upper() != "RESEARCH":
            raise HTTPException(
                status_code=400,
                detail="use_judgments 只能搭配 task=RESEARCH，避免把研究檢索誤當個案法律結論",
            )
        results = await asyncio.to_thread(
            _search_judgments,
            body.message,
            body.judgment_top_k,
            jid=body.judgment_jid,
            year=body.judgment_year,
        )
        if results is None:
            context = ExecutionContext(execution_id=rid, user_goal=body.message, task_mode=TaskMode.RESEARCH)
            meta = AnswerMeta(
                execution_id=rid, task_mode=context.task_mode, risk_level=context.risk_level,
                decision=DeliveryDecision.STOP, strictness_level=DeliveryDecision.STOP.strictness,
                tool_failures=["judgment: unavailable"],
            )
            return JSONResponse(
                status_code=503,
                content=_chat_payload(body, context, meta, "判決來源暫時無法查詢，請稍後重試。", rid),
            )

        from zhiyan_legal.judgment_answer import build_judgment_research_context

        context = build_judgment_research_context(
            body.message,
            results,
            execution_id=rid,
        )

    try:
        context, meta, content = await get_engine().query_async(
            body.message,
            conversation_history=body.conversation_history,
            task=body.task,
            context=context,
        )
    except ProviderError as exc:
        logger.warning("[%s] 提供商錯誤 (%s)", rid, type(exc).__name__)
        raise HTTPException(status_code=502, detail="模型供應商無法完成請求") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.error("[%s] 查詢失敗 (%s)", rid, type(exc).__name__)
        raise HTTPException(status_code=500, detail="查詢失敗") from exc

    payload = _chat_payload(body, context, meta, content, rid)
    status_code = _chat_status_code(meta)
    if status_code != 200:
        logger.warning("[%s] application decision=%s status=%d", rid, meta.decision.value, status_code)
        return JSONResponse(status_code=status_code, content=payload)
    return ChatResponse(**payload)


def _chat_payload(body: ChatRequest, context: ExecutionContext, meta: AnswerMeta, content: str, rid: str) -> dict:
    """Adapt one canonical execution result to the HTTP response contract."""
    legal = any(term in body.message for term in ("法", "契約", "判決", "訴訟", "條"))
    return {
        "content": content or "application engine returned no content",
        "model": body.model or "canonical-application-engine",
        "mode": "legal" if legal else "general",
        "tokens_in": 0,
        "tokens_out": 0,
        "mode_label": "⚖️ 法律分析模式" if legal else "💬 一般對話模式",
        "request_id": rid or meta.execution_id,
        "decision": meta.decision.value,
        "answer_meta": meta.model_dump(mode="json"),
        "citations": _chat_citations(context),
        "error": "; ".join(meta.tool_failures) or None,
    }


def _chat_citations(context: ExecutionContext) -> list[dict[str, Any]]:
    """Export the canonical provenance and suppress broken or withdrawn references."""
    sources = {item.source_id: item for item in context.evidence}
    claims = {item.claim_id: item for item in context.claims}
    citation_ids = Counter(item.citation_id for item in context.citations)
    if len(sources) != len(context.evidence) or len(claims) != len(context.claims):
        return []
    dates = applicable_dates(context)
    output: list[dict[str, Any]] = []
    for citation in context.citations:
        evidence = sources.get(citation.source_id)
        claim = claims.get(citation.claim_id)
        if (
            evidence is None or claim is None or evidence.withdrawn
            or citation_ids[citation.citation_id] != 1
            or not matches_citation(claim, citation, evidence)
        ):
            continue
        status = evidence.verification
        if claim.materiality is ClaimMateriality.CORE:
            results = [assess_support(claim, citation, evidence, context.jurisdiction, day) for day in dates]
            for adverse_status in (VerificationStatus.CONFLICT, VerificationStatus.STALE, VerificationStatus.UNVERIFIED):
                if adverse_status in results:
                    status = adverse_status
                    break
        output.append(
            {
                "citation_id": str(citation.citation_id),
                "claim_id": str(citation.claim_id),
                "source_id": str(citation.source_id),
                "source_type": evidence.source_type.value,
                "title": evidence.title,
                "locator": citation.locator,
                "exact_quote": citation.exact_quote,
                "evidence_level": citation.evidence_level.value,
                "verification": status.value,
                "version": evidence.version,
                "effective_at": (
                    evidence.effective_at.isoformat()
                    if evidence.effective_at is not None
                    else None
                ),
                "verified_at": citation.verified_at.isoformat(),
            }
        )
    return output


def _chat_status_code(meta: AnswerMeta) -> int:
    """Map a decision to a non-success transport status when delivery fails."""
    if meta.tool_failures and any(item.startswith("provider:") for item in meta.tool_failures):
        return 502
    return {
        DeliveryDecision.DELIVER: 200,
        DeliveryDecision.ASK: 400,
        DeliveryDecision.SAFE: 403,
        DeliveryDecision.HUMAN_REVIEW: 403,
        DeliveryDecision.STOP: 422,
    }[meta.decision]


@app.post("/api/reload")
@limiter.limit("10/minute")
async def reload_docs(request: Request):
    """重新載入法律規格文件（更新 docs/ 後呼叫）"""
    engine = get_engine()
    rid = request.state.request_id

    try:
        doc_count = len(list(DOCS_DIR.rglob("*.md")))
        logger.info("[%s] 文件重新載入完成: %d 份", rid, doc_count)
        return {"status": "ok", "docs_loaded": doc_count, "request_id": rid}
    except Exception as e:
        logger.error("[%s] 重新載入失敗 (%s)", rid, type(e).__name__)
        raise HTTPException(status_code=500, detail="重新載入失敗") from e


@app.get("/api/centers")
@limiter.limit(_RATE_LIMIT)
def get_centers(request: Request):
    """回傳十大功能域中心的清單、能力與健康狀態。"""
    registry = build_default_centers()
    return {
        "count": len(registry.all()),
        "dependency_problems": registry.validate(),
        "centers": [
            {
                "key": center.key,
                "name": center.name,
                "ready": center.status().ready,
                "detail": center.status().detail,
                "dependencies": sorted(center.dependencies()),
                "capabilities": [
                    {
                        "name": cap.name,
                        "kind": cap.kind,
                        "description": cap.description,
                        "entrypoint": cap.entrypoint,
                    }
                    for cap in center.capabilities()
                ],
            }
            for center in registry.all()
        ],
    }


# ─── 靜態檔案服務（前端 SPA） ──────────────────────────

if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")


# ─── 直接執行 ──────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("APP_PORT", "8000"))
    host = os.getenv("APP_HOST", "0.0.0.0")
    workers = int(os.getenv("APP_WORKERS", "1"))

    print(f"\n{'='*50}")
    print(f"  📋 智研 AI 法律系統 · SaaS 版 v2.0")
    print(f"  🌐 http://localhost:{port}")
    print(f"  ⚙️  workers={workers} | rate_limit={_RATE_LIMIT}")
    print(f"{'='*50}\n")

    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        workers=workers,
        reload=(workers == 1),
    )
