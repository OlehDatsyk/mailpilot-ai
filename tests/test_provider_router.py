"""
Tests for the provider fallback chain and routing logic. Uses fake
providers (no real network calls) to deterministically exercise the
fallback path.
"""
from __future__ import annotations

from ai_provider import AIProvider, ProviderRateLimitError, ProviderResponse
from provider_router import ProviderRouter


class FakeProvider(AIProvider):
    """A test double that either succeeds or raises a retryable error."""

    def __init__(self, name: str, should_fail: bool = False):
        super().__init__(api_key="fake-key", model="fake-model")
        self.name = name
        self.should_fail = should_fail
        self.call_count = 0

    def _call(self, system_prompt, user_prompt, *, temperature, max_tokens):
        self.call_count += 1
        if self.should_fail:
            raise ProviderRateLimitError(self.name)
        return ProviderResponse(text='{"result": "ok"}', provider=self.name, model=self.model)


def _make_router(openai_fails=True, anthropic_fails=False, gemini_fails=False):
    router = ProviderRouter()
    router.providers = {
        "openai": FakeProvider("openai", should_fail=openai_fails),
        "anthropic": FakeProvider("anthropic", should_fail=anthropic_fails),
        "gemini": FakeProvider("gemini", should_fail=gemini_fails),
    }
    return router


def test_fallback_chain_order_default():
    router = _make_router()
    chain = router.fallback_chain("classification")
    # task_provider_classification default is "gemini", so it should be first,
    # followed by primary/fallback/secondary in order, de-duplicated.
    assert chain[0] == "gemini"
    assert set(chain) == {"openai", "anthropic", "gemini"}


def test_run_json_task_falls_back_to_next_provider():
    router = _make_router(openai_fails=True, anthropic_fails=False)
    router.user_preferred_provider = "openai"
    result = router.run_json_task("reply_generation", "system", "user")
    assert result.success is True
    assert result.provider != "openai"
    assert result.fallback_used is True


def test_run_json_task_all_providers_fail():
    router = _make_router(openai_fails=True, anthropic_fails=True, gemini_fails=True)
    result = router.run_json_task("analysis", "system", "user")
    assert result.success is False
    assert result.error


def test_run_json_task_no_providers_configured():
    router = ProviderRouter()
    router.providers = {
        "openai": FakeProvider("openai"),
        "anthropic": FakeProvider("anthropic"),
        "gemini": FakeProvider("gemini"),
    }
    for p in router.providers.values():
        p.api_key = None  # simulate missing API keys
    result = router.run_json_task("planning", "system", "user")
    assert result.success is False
