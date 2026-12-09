from typing import Any

import pytest
from google.genai import errors

from ticket_api import llm, suggestions
from ticket_api.schemas import TicketCategory, TicketPriority, TicketSuggestion


class FakeResponse:
    def __init__(
        self,
        parsed: TicketSuggestion | dict[str, Any] | None = None,
        text: str | None = None,
    ) -> None:
        self.parsed = parsed
        self.text = text


class FakeClient:
    def __init__(
        self,
        responses: list[FakeResponse] | None = None,
        error: BaseException | None = None,
    ) -> None:
        self.responses = list(responses or [])
        self.error = error
        self.calls: list[dict[str, Any]] = []
        self.closed = False
        self.models = self

    def __enter__(self) -> "FakeClient":
        return self

    def __exit__(self, *_args: object) -> bool:
        self.closed = True
        return False

    def generate_content(self, **kwargs: Any) -> FakeResponse:
        self.calls.append(kwargs)

        if self.error is not None:
            raise self.error

        return self.responses.pop(0)


@pytest.fixture(autouse=True)
def gemini_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-api-key")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_TIMEOUT_MS", raising=False)


def _patch_client(
    monkeypatch: pytest.MonkeyPatch,
    client: FakeClient,
) -> dict[str, Any]:
    captured: dict[str, Any] = {}

    def fake_create_client(api_key: str, timeout_ms: int) -> FakeClient:
        captured["api_key"] = api_key
        captured["timeout_ms"] = timeout_ms
        return client

    monkeypatch.setattr(suggestions, "_create_client", fake_create_client)
    return captured


def test_suggest_ticket_fields_returns_validated_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = FakeClient(
        responses=[FakeResponse(parsed={"category": "network", "priority": "high"})]
    )
    captured = _patch_client(monkeypatch, client)

    result = suggestions.suggest_ticket_fields(
        "Wi-Fi outage",
        "The whole floor cannot connect to Wi-Fi.",
    )

    assert isinstance(result, TicketSuggestion)
    assert result.category == TicketCategory.NETWORK
    assert result.priority == TicketPriority.HIGH
    assert captured["api_key"] == "test-api-key"
    assert captured["timeout_ms"] == llm.DEFAULT_TIMEOUT_MS
    assert client.closed is True
    assert len(client.calls) == 1
    assert "Wi-Fi outage" in client.calls[0]["contents"]
    assert client.calls[0]["model"] == suggestions.DEFAULT_MODEL
    config = client.calls[0]["config"]
    assert config.response_mime_type == "application/json"
    assert config.response_schema is TicketSuggestion


def test_suggest_ticket_fields_accepts_sdk_parsed_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parsed_model = TicketSuggestion(
        category=TicketCategory.SOFTWARE,
        priority=TicketPriority.MEDIUM,
    )
    client = FakeClient(responses=[FakeResponse(parsed=parsed_model)])
    _patch_client(monkeypatch, client)

    result = suggestions.suggest_ticket_fields("App crash", "The app closes.")

    assert result == parsed_model


def test_suggest_ticket_fields_validates_raw_text_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = FakeClient(
        responses=[
            FakeResponse(
                parsed=None,
                text='{"category": "access", "priority": "low"}',
            )
        ]
    )
    _patch_client(monkeypatch, client)

    result = suggestions.suggest_ticket_fields(
        "Password reset",
        "I need my password reset.",
    )

    assert result.category == TicketCategory.ACCESS
    assert result.priority == TicketPriority.LOW


def test_suggest_ticket_fields_retries_once_then_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = FakeClient(
        responses=[
            FakeResponse(parsed={"category": "unknown", "priority": "high"}),
            FakeResponse(parsed={"category": "hr", "priority": "low"}),
        ]
    )
    _patch_client(monkeypatch, client)

    result = suggestions.suggest_ticket_fields(
        "Payslip request",
        "I cannot find my latest payslip.",
    )

    assert result.category == TicketCategory.HR
    assert result.priority == TicketPriority.LOW
    assert len(client.calls) == 2


def test_suggest_ticket_fields_raises_clear_error_after_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    invalid_response = FakeResponse(
        parsed={"category": "unknown", "priority": "high"},
        text='{"category": "unknown", "priority": "high"}',
    )
    client = FakeClient(responses=[invalid_response, invalid_response])
    _patch_client(monkeypatch, client)

    with pytest.raises(
        suggestions.SuggestionError,
        match="invalid structured output after 2 attempts",
    ):
        suggestions.suggest_ticket_fields("Broken", "Still broken")

    assert len(client.calls) == 2


def test_suggest_ticket_fields_uses_configured_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-model")
    client = FakeClient(
        responses=[FakeResponse(parsed={"category": "finance", "priority": "medium"})]
    )
    _patch_client(monkeypatch, client)

    suggestions.suggest_ticket_fields("Invoice", "An invoice is missing.")

    assert client.calls[0]["model"] == "gemini-test-model"
    assert suggestions.model_name() == "gemini-test-model"


def test_suggest_ticket_fields_requires_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    def unexpected_client(_api_key: str, _timeout_ms: int) -> None:
        pytest.fail("The Gemini client must not be created without an API key.")

    monkeypatch.setattr(suggestions, "_create_client", unexpected_client)

    with pytest.raises(llm.LLMConfigError, match="GEMINI_API_KEY"):
        suggestions.suggest_ticket_fields("Title", "Description")


def test_suggest_ticket_fields_rejects_blank_input() -> None:
    with pytest.raises(ValueError, match="title"):
        suggestions.suggest_ticket_fields("   ", "Description")

    with pytest.raises(ValueError, match="description"):
        suggestions.suggest_ticket_fields("Title", "   ")


def test_suggest_ticket_fields_maps_rate_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error = errors.ClientError(
        429,
        {"error": {"code": 429, "message": "Quota exceeded"}},
    )
    client = FakeClient(error=error)
    _patch_client(monkeypatch, client)

    with pytest.raises(llm.LLMRateLimitError, match="rate limit"):
        suggestions.suggest_ticket_fields("Title", "Description")


def test_suggest_ticket_fields_maps_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = FakeClient(error=TimeoutError("slow"))
    _patch_client(monkeypatch, client)

    with pytest.raises(llm.LLMTimeoutError, match="timed out"):
        suggestions.suggest_ticket_fields("Title", "Description")


def test_suggest_ticket_fields_maps_api_error_without_exposing_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error = errors.ServerError(
        500,
        {"error": {"code": 500, "message": "Internal failure"}},
    )
    client = FakeClient(error=error)
    _patch_client(monkeypatch, client)

    with pytest.raises(llm.LLMAPIError) as excinfo:
        suggestions.suggest_ticket_fields("Title", "Description")

    message = str(excinfo.value)
    assert "500" in message
    assert "Internal failure" in message
    assert "test-api-key" not in message
