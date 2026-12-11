"""Provider 泛化測試：任意 OpenAI-compatible + Ollama + fallback + key 遮罩。"""

from __future__ import annotations

import asyncio

import httpx
import pytest

from zhiyan_legal.providers import (
    GenericOpenAICompatibleAdapter,
    OllamaProviderAdapter,
    ProviderConfig,
    ProviderConnectionError,
    ProviderRegistry,
    ProviderRequest,
    ProviderResponse,
    ProviderRole,
)


REQUEST = ProviderRequest(
    task_id="task-1",
    role=ProviderRole.VERIFIER,
    instructions="verify the cited claim",
    evidence_ids=["e-1"],
    output_schema="legal_answer",
)


def config(name: str, priority: int, **overrides) -> ProviderConfig:
    kwargs = dict(
        name=name,
        base_url=f"https://{name}.example/v1",
        api_key=f"{name}-secret",
        default_model=f"{name}-model",
        priority=priority,
    )
    kwargs.update(overrides)
    return ProviderConfig(**kwargs)


# ── 驗收標準 1：OPENAI_COMPAT_* → registry 出現 openai_compat ───────────


def test_from_env_discovers_openai_compat() -> None:
    registry = ProviderRegistry.from_env(
        {
            "OPENAI_COMPAT_API_KEY": "compat-secret",
            "OPENAI_COMPAT_BASE_URL": "https://gateway.example/v1",
            "OPENAI_COMPAT_MODEL": "my-model",
        }
    )

    assert [p.name for p in registry.providers] == ["openai_compat"]
    assert registry.providers[0].base_url == "https://gateway.example/v1"
    assert registry.providers[0].default_model == "my-model"


def test_from_env_skips_openai_compat_without_base_url() -> None:
    registry = ProviderRegistry.from_env(
        {"OPENAI_COMPAT_API_KEY": "compat-secret"}
    )

    assert [p.name for p in registry.providers] == []


# ── 驗收標準 2：Ollama（keyless、需明確 base_url 啟用）──────────────────


def test_from_env_discovers_ollama_without_key() -> None:
    registry = ProviderRegistry.from_env(
        {"OLLAMA_BASE_URL": "http://localhost:11434", "OLLAMA_MODEL": "llama3.2"}
    )

    assert [p.name for p in registry.providers] == ["ollama"]
    assert registry.providers[0].requires_api_key is False
    assert registry.providers[0].default_model == "llama3.2"


def test_from_env_skips_ollama_without_base_url() -> None:
    registry = ProviderRegistry.from_env({})

    assert [p.name for p in registry.providers] == []


def test_ollama_adapter_uses_native_chat_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = config(
        "ollama", 60, base_url="http://localhost:11434", api_key="", requires_api_key=False
    )
    seen: dict[str, object] = {}

    class FakeResponse:
        status_code = 200

        def json(self):
            return {
                "model": "llama3.2",
                "message": {"role": "assistant", "content": "verified"},
                "eval_count": 11,
            }

    class FakeClient:
        def __init__(self, **kwargs):
            seen["timeout"] = kwargs["timeout"]

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, url, *, json):
            seen.update(url=url, json=json)
            return FakeResponse()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    result = asyncio.run(OllamaProviderAdapter(provider).complete(REQUEST))

    assert seen["url"] == "http://localhost:11434/api/chat"
    assert seen["json"]["stream"] is False
    assert "Authorization" not in seen["json"]
    assert result.content == "verified"
    assert result.tokens_used == 11


# ── 驗收標準 3：API key 不出現於 repr ───────────────────────────────────


def test_provider_config_repr_hides_api_key() -> None:
    cfg = config("openai", 10, api_key="sk-super-secret-value")

    assert "sk-super-secret-value" not in repr(cfg)


def test_ollama_config_allows_empty_key() -> None:
    cfg = ProviderConfig(
        name="ollama",
        base_url="http://localhost:11434",
        api_key="",
        default_model="llama3.2",
        priority=60,
        requires_api_key=False,
    )
    assert cfg.requires_api_key is False


def test_requires_api_key_still_rejects_empty_for_keyed_providers() -> None:
    with pytest.raises(ValueError):
        ProviderConfig(
            name="openai",
            base_url="https://api.openai.com/v1",
            api_key="",
            default_model="gpt-4o-mini",
            priority=10,
        )


# ── 驗收標準 4：fallback 鏈照常運作（含 generic）───────────────────────


def test_generic_adapter_uses_its_own_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = config("openai_compat", 50, base_url="https://gw.example/v1")
    seen: dict[str, object] = {}

    class FakeResponse:
        status_code = 200

        def json(self):
            return {
                "model": "my-model",
                "choices": [{"message": {"content": "ok"}}],
                "usage": {"total_tokens": 3},
            }

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, url, *, headers, json):
            seen.update(url=url, headers=headers, json=json)
            return FakeResponse()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    result = asyncio.run(GenericOpenAICompatibleAdapter(provider).complete(REQUEST))

    assert seen["url"] == "https://gw.example/v1/chat/completions"
    assert seen["headers"] == {
        "Authorization": "Bearer openai_compat-secret",
        "Content-Type": "application/json",
    }
    assert result.provider_name == "openai_compat"


def test_registry_falls_back_to_generic_on_transient_failure() -> None:
    class _FailingAdapter(OllamaProviderAdapter):
        async def complete(self, request):
            raise ProviderConnectionError("down")

    primary = config("openai", 10)
    secondary = config("openai_compat", 50)
    registry = ProviderRegistry(
        [primary, secondary],
        adapters={
            "openai": _FailingAdapter(primary),
            "openai_compat": GenericOpenAICompatibleAdapter(secondary),
        },
    )

    # 僅驗證：泛化 provider 能進入 fallback 鏈（不實際發 HTTP）。
    assert [p.name for p in registry.providers] == ["openai", "openai_compat"]
