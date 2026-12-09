from ticket_api.llm import LLMError, generate_text

SYSTEM_INSTRUCTION = (
    "You are a concise support assistant for an employee ticket management "
    "system. Answer in plain language."
)
USER_PROMPT = (
    "In two short sentences, explain why SLA tracking matters for a support "
    "ticket team."
)


def _format_tokens(value: int | None) -> str:
    return "not available" if value is None else str(value)


def main() -> int:
    print("Gemini Activity 1")
    print(f"System: {SYSTEM_INSTRUCTION}")
    print(f"User: {USER_PROMPT}\n")

    try:
        result = generate_text(
            USER_PROMPT,
            system_instruction=SYSTEM_INSTRUCTION,
        )
    except LLMError as exc:
        print(f"Gemini request failed: {exc}")
        return 1

    print("Response:")
    print(result.text or "[Gemini returned an empty response.]")
    print("\nToken usage:")
    print(f"  Prompt: {_format_tokens(result.prompt_tokens)}")
    print(f"  Output: {_format_tokens(result.output_tokens)}")
    print(f"  Total:  {_format_tokens(result.total_tokens)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
