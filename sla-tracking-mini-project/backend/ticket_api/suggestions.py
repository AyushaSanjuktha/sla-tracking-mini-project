"""Gemini structured-output helper for ticket category and priority suggestions."""

import os

from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from ticket_api import llm
from ticket_api.schemas import TicketSuggestion


# Activity 1's default (gemini-2.5-flash) is no longer available to new API
# keys, so suggestions use the same fallback as Activities 3 and 4 while
# honoring GEMINI_MODEL.
DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_SYSTEM_INSTRUCTION = (
    "You classify employee support tickets. "
    "Choose exactly one category from: hardware, software, network, access, "
    "hr, facilities, finance, other. "
    "Choose exactly one priority from: low, medium, high. "
    "Use high when work is blocked or many people are affected, medium for a "
    "normal issue, and low for a minor request. "
    "Use only the ticket title and description."
)
DEFAULT_MAX_ATTEMPTS = 2


class SuggestionError(llm.LLMError):
    """Raised when Gemini output cannot be validated after retrying."""


def _create_client(api_key: str, timeout_ms: int) -> genai.Client:
    return llm._create_client(api_key, timeout_ms)


def _model_name() -> str:
    return os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_MODEL


def model_name() -> str:
    """Return the Gemini model name used for suggestions."""
    return _model_name()


def _build_config() -> types.GenerateContentConfig:
    return types.GenerateContentConfig(
        system_instruction=DEFAULT_SYSTEM_INSTRUCTION,
        response_mime_type="application/json",
        response_schema=TicketSuggestion,
        temperature=0.1,
        max_output_tokens=256,
    )


def _parse_response(
    response: types.GenerateContentResponse,
) -> TicketSuggestion:
    """Validate the SDK-parsed result, falling back to the raw JSON text."""
    parsed = response.parsed

    if isinstance(parsed, TicketSuggestion):
        return TicketSuggestion.model_validate(parsed)

    if isinstance(parsed, dict):
        return TicketSuggestion.model_validate(parsed)

    text = llm._response_text(response)

    if not text.strip():
        raise ValueError("Gemini returned an empty response.")

    return TicketSuggestion.model_validate_json(text)


def suggest_ticket_fields(
    title: str,
    description: str,
    *,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> TicketSuggestion:
    """Suggest a validated category and priority for one ticket."""
    if not title or not title.strip():
        raise ValueError("title must not be empty")

    if not description or not description.strip():
        raise ValueError("description must not be empty")

    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")

    api_key = llm._require_api_key()
    model = _model_name()
    timeout_ms = llm._timeout_ms()
    config = _build_config()
    prompt = f"Title: {title.strip()}\n\nDescription: {description.strip()}"
    last_error: ValidationError | ValueError | None = None

    try:
        with _create_client(api_key, timeout_ms) as client:
            for _ in range(max_attempts):
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=config,
                )

                try:
                    return _parse_response(response)
                except (ValidationError, ValueError) as exc:
                    last_error = exc
    except errors.APIError as exc:
        if exc.code == 429:
            raise llm.LLMRateLimitError(
                "Gemini rate limit reached. Please wait and try again later."
            ) from exc

        detail = exc.message or "request failed"
        raise llm.LLMAPIError(
            f"Gemini API request failed ({exc.code}): {detail}"
        ) from exc
    except llm._TIMEOUT_EXCEPTIONS as exc:
        raise llm.LLMTimeoutError(
            f"Gemini request timed out after {timeout_ms} ms."
        ) from exc
    except llm._HTTP_EXCEPTIONS as exc:
        raise llm.LLMAPIError(
            "Could not reach the Gemini API. Check your network connection."
        ) from exc

    raise SuggestionError(
        "Gemini returned invalid structured output after "
        f"{max_attempts} attempts. Expected a valid category and priority."
    ) from last_error
