import asyncio
import time

from ticket_api.llm import LLMConfigError, LLMError
from ticket_api.streaming import stream_text, stream_text_async


SYSTEM_INSTRUCTION = (
    "You are a concise support assistant for an employee ticket management "
    "system. Answer in plain language."
)
USER_PROMPT = (
    "In three short sentences, explain how SLA tracking helps a support team "
    "respond to customers faster."
)


def _print_intro(label: str) -> None:
    print(f"{label} streaming")
    print(f"System: {SYSTEM_INSTRUCTION}")
    print(f"User: {USER_PROMPT}\n")


def _print_timing(
    first_chunk_seconds: float | None,
    elapsed_seconds: float,
    characters: int,
) -> None:
    first = (
        "n/a" if first_chunk_seconds is None else f"{first_chunk_seconds:.2f}s"
    )
    print(
        f"\nFirst chunk: {first} | Total: {elapsed_seconds:.2f}s | "
        f"Characters: {characters}"
    )


def run_sync() -> int:
    _print_intro("Sync")
    started = time.perf_counter()
    first_chunk_seconds: float | None = None
    parts: list[str] = []

    try:
        for chunk in stream_text(
            USER_PROMPT,
            system_instruction=SYSTEM_INSTRUCTION,
        ):
            if first_chunk_seconds is None:
                first_chunk_seconds = time.perf_counter() - started
            parts.append(chunk)
            print(chunk, end="", flush=True)
    except LLMConfigError as exc:
        print(f"\nConfiguration error: {exc}")
        return 1
    except LLMError as exc:
        print(f"\nGemini streaming failed: {exc}")
        return 1

    elapsed = time.perf_counter() - started
    print()
    if not parts:
        print("[Gemini returned an empty response.]")
    _print_timing(first_chunk_seconds, elapsed, len("".join(parts)))
    return 0


async def run_async() -> int:
    _print_intro("Async")
    started = time.perf_counter()
    first_chunk_seconds: float | None = None
    parts: list[str] = []

    try:
        async for chunk in stream_text_async(
            USER_PROMPT,
            system_instruction=SYSTEM_INSTRUCTION,
        ):
            if first_chunk_seconds is None:
                first_chunk_seconds = time.perf_counter() - started
            parts.append(chunk)
            print(chunk, end="", flush=True)
    except LLMConfigError as exc:
        print(f"\nConfiguration error: {exc}")
        return 1
    except LLMError as exc:
        print(f"\nGemini streaming failed: {exc}")
        return 1

    elapsed = time.perf_counter() - started
    print()
    if not parts:
        print("[Gemini returned an empty response.]")
    _print_timing(first_chunk_seconds, elapsed, len("".join(parts)))
    return 0


def main() -> int:
    print("Gemini Activity 4 - Streaming Responses\n")

    status = run_sync()
    if status != 0:
        return status

    print("\n" + "-" * 60 + "\n")
    return asyncio.run(run_async())


if __name__ == "__main__":
    raise SystemExit(main())
