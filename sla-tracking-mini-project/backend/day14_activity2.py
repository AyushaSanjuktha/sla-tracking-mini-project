from ticket_api.groq_llm import LLMError, generate_text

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
    print("Groq Activity 2 (OpenAI-compatible Responses API)")
    print(f"System: {SYSTEM_INSTRUCTION}")
    print(f"User: {USER_PROMPT}\n")

    try:
        result = generate_text(
            USER_PROMPT,
            system_instruction=SYSTEM_INSTRUCTION,
        )
    except LLMError as exc:
        print(f"Groq request failed: {exc}")
        return 1

    print("Response:")
    print(result.text or "[Groq returned an empty response.]")
    print("\nToken usage:")
    print(f"  Prompt: {_format_tokens(result.prompt_tokens)}")
    print(f"  Output: {_format_tokens(result.output_tokens)}")
    print(f"  Total:  {_format_tokens(result.total_tokens)}")

    print("\nRequest/response structure comparison:")
    print("  Activity 1 (Gemini):")
    print("    request:  client.models.generate_content(")
    print("                model=..., contents=user_prompt,")
    print("                config=GenerateContentConfig(system_instruction=...))")
    print("    response: response.text, response.usage_metadata")
    print("              .prompt_token_count / .candidates_token_count /")
    print("              .total_token_count")
    print("  Activity 2 (Groq via OpenAI SDK):")
    print("    request:  client.responses.create(")
    print("                model=..., instructions=system_instruction,")
    print("                input=user_prompt)")
    print("    response: response.output_text, response.usage")
    print("              .input_tokens / .output_tokens / .total_tokens")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
