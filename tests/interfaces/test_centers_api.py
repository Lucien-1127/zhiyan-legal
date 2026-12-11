"""GET /api/centers 端點契約測試（Stage 3：Web 前端及 API）。

把 Stage 2 建立的 Center 抽象接到 HTTP 邊界，讓系統管理中心能查詢
十大功能域中心的清單、能力與健康狀態。
"""

import httpx
import pytest

from backend import main as backend_main


@pytest.mark.asyncio
async def test_centers_api_returns_ten_centers(monkeypatch):
    monkeypatch.setattr(backend_main.limiter, "enabled", False)
    transport = httpx.ASGITransport(app=backend_main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/centers")

    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 10
    keys = {c["key"] for c in data["centers"]}
    assert keys == {
        "law-research",
        "judgment-research",
        "case-management",
        "document-work",
        "regulation-monitor",
        "research-engine",
        "knowledge-management",
        "system-admin",
        "web-frontend",
        "mobile",
    }


@pytest.mark.asyncio
async def test_centers_api_case_management_has_mixed_capabilities(monkeypatch):
    monkeypatch.setattr(backend_main.limiter, "enabled", False)
    transport = httpx.ASGITransport(app=backend_main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/centers")

    data = response.json()
    case_mgmt = next(c for c in data["centers"] if c["key"] == "case-management")
    assert case_mgmt["ready"] is True
    kinds = {cap["kind"] for cap in case_mgmt["capabilities"]}
    assert "module" in kinds, "case-management 應有已實作的模組能力"
    assert "planned" in kinds, "case-management 應有規劃中的能力"


@pytest.mark.asyncio
async def test_centers_api_reports_no_dependency_problems(monkeypatch):
    monkeypatch.setattr(backend_main.limiter, "enabled", False)
    transport = httpx.ASGITransport(app=backend_main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/centers")

    data = response.json()
    assert data["dependency_problems"] == []


@pytest.mark.asyncio
async def test_centers_api_each_center_has_name_and_status(monkeypatch):
    monkeypatch.setattr(backend_main.limiter, "enabled", False)
    transport = httpx.ASGITransport(app=backend_main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/centers")

    for center in response.json()["centers"]:
        assert center["key"]
        assert center["name"]
        assert "ready" in center
        assert "dependencies" in center
        assert "capabilities" in center
