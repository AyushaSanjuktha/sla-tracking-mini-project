"""Offline-prepared evaluation runner for the 20-ticket AI triage review set.

This script reuses the existing triage service in
``ticket_api.suggestions.suggest_ticket_with_metrics`` so that prompt loading,
PII masking, retries, timeout handling, token usage, and latency all behave the
same as the application.

It never writes to the application database. The ``/tickets/suggest`` endpoint
persists a ``ticket_ai_suggestions`` row, so the runner calls the service
function directly instead. The input CSV is only read; results go to a separate
output CSV.

Usage (from ``sla-tracking-mini-project/backend``)::

    $env:GEMINI_API_KEY = "<your-api-key>"
    uv run python evaluate_triage.py

Re-run with a different input or output path::

    uv run python evaluate_triage.py --input ..\\triage_evaluation_20_review.csv \
        --output ..\\triage_evaluation_results.csv
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

from ticket_api import llm, suggestions
from ticket_api.schemas import TicketCategory, TicketPriority

STATUS_OK = "ok"
STATUS_FAILED = "failed"
STATUS_SKIPPED = "skipped"
REVIEWED_STATUS = "reviewed"
ALLOWED_CATEGORIES = {category.value for category in TicketCategory}
ALLOWED_PRIORITIES = {priority.value for priority in TicketPriority}
DATABASE_SUFFIXES = {".db", ".db3", ".sqlite", ".sqlite3"}
SQLITE_HEADER = b"SQLite format 3\x00"

RESULT_FIELDS = [
    "ticket_id",
    "title",
    "description",
    "channel",
    "expected_category",
    "predicted_category",
    "category_correct",
    "expected_priority",
    "predicted_priority",
    "priority_correct",
    "suggested_reply",
    "model",
    "prompt_version",
    "prompt_tokens",
    "completion_tokens",
    "total_tokens",
    "latency_ms",
    "status",
    "error",
]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = PROJECT_ROOT / "triage_evaluation_20_review.csv"


def _default_output() -> Path:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return PROJECT_ROOT / f"triage_evaluation_results_{timestamp}.csv"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run AI triage over the 20-ticket evaluation CSV.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help=f"Evaluation CSV to read (default: {DEFAULT_INPUT}).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Results CSV to write (default: timestamped file in project root).",
    )
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=suggestions.DEFAULT_MAX_ATTEMPTS,
        help=(
            "Provider attempts per ticket, including retries "
            f"(default: {suggestions.DEFAULT_MAX_ATTEMPTS})."
        ),
    )
    return parser.parse_args(argv)


def _resolve_expected_column(fieldnames: list[str]) -> str:
    """Return the CSV column that holds the expected category label."""
    if "expected_category" in fieldnames:
        return "expected_category"

    # The provided 20-ticket review CSV uses this header instead.
    if "proposed_category" in fieldnames:
        return "proposed_category"

    raise ValueError(
        "Input CSV needs an 'expected_category' column "
        "(or the older 'proposed_category' column)."
    )


def _normalise(value: str | None) -> str:
    return (value or "").strip().lower()


def _looks_like_database_path(path: Path) -> bool:
    suffix = path.suffix.lower()
    return suffix in DATABASE_SUFFIXES or suffix.startswith(
        (".db", ".sqlite")
    )


def _is_sqlite_database(path: Path) -> bool:
    if not path.is_file():
        return False

    try:
        with path.open("rb") as handle:
            return handle.read(len(SQLITE_HEADER)) == SQLITE_HEADER
    except OSError:
        return False


def _validate_output_path(input_path: Path, output_path: Path) -> str | None:
    """Reject unsafe output paths before any rows are processed."""
    if output_path == input_path:
        return "Output path must differ from the input CSV."

    if _looks_like_database_path(output_path):
        return f"Output path looks like a database file: {output_path}"

    if _is_sqlite_database(output_path):
        return f"Output path is an existing SQLite database: {output_path}"

    if output_path.exists() and output_path.is_dir():
        return f"Output path is a directory: {output_path}"

    return None


def _validate_input_rows(
    fieldnames: list[str],
    rows: list[dict[str, str]],
    expected_column: str,
) -> list[str]:
    """Validate reviewed labels and supported values before any Gemini call."""
    errors: list[str] = []

    if "category_label_status" not in fieldnames:
        errors.append(
            "Input CSV needs a 'category_label_status' column so labels can "
            "be confirmed as REVIEWED before evaluation."
        )
        return errors

    if not rows:
        errors.append("Input CSV has no data rows.")
        return errors

    unreviewed: list[str] = []
    invalid_categories: list[tuple[str, str]] = []
    invalid_priorities: list[tuple[str, str]] = []

    for position, row in enumerate(rows, start=2):
        ticket_id = row.get("ticket_id", "").strip() or f"row {position}"

        if _normalise(row.get("category_label_status")) != REVIEWED_STATUS:
            unreviewed.append(ticket_id)

        category = _normalise(row.get(expected_column))
        if category not in ALLOWED_CATEGORIES:
            invalid_categories.append((ticket_id, category or "<blank>"))

        priority = _normalise(row.get("expected_priority"))
        if priority not in ALLOWED_PRIORITIES:
            invalid_priorities.append((ticket_id, priority or "<blank>"))

    if unreviewed:
        errors.append(
            "All category labels must be REVIEWED before evaluation. "
            f"Unreviewed tickets ({len(unreviewed)}): "
            + ", ".join(unreviewed)
        )

    if invalid_categories:
        details = ", ".join(
            f"{ticket_id}={value}"
            for ticket_id, value in invalid_categories
        )
        errors.append(
            "Unsupported expected categories. Allowed values: "
            + ", ".join(sorted(ALLOWED_CATEGORIES))
            + f". Invalid tickets: {details}"
        )

    if invalid_priorities:
        details = ", ".join(
            f"{ticket_id}={value}"
            for ticket_id, value in invalid_priorities
        )
        errors.append(
            "Unsupported expected priorities. Allowed values: "
            + ", ".join(sorted(ALLOWED_PRIORITIES))
            + f". Invalid tickets: {details}"
        )

    return errors


def _bool_text(value: bool) -> str:
    return "true" if value else "false"


def _failed_result(
    row: dict[str, str],
    *,
    status: str,
    error: str,
    expected_category: str,
    expected_priority: str,
) -> dict[str, str]:
    return {
        "ticket_id": row.get("ticket_id", "").strip(),
        "title": row.get("title", "").strip(),
        "description": row.get("description", "").strip(),
        "channel": row.get("channel", "").strip(),
        "expected_category": expected_category,
        "predicted_category": "",
        "category_correct": "",
        "expected_priority": expected_priority,
        "predicted_priority": "",
        "priority_correct": "",
        "suggested_reply": "",
        "model": suggestions.model_name(),
        "prompt_version": suggestions.prompt_version(),
        "prompt_tokens": "",
        "completion_tokens": "",
        "total_tokens": "",
        "latency_ms": "",
        "status": status,
        "error": error,
    }


def _evaluate_row(
    row: dict[str, str],
    expected_column: str,
    max_attempts: int,
) -> dict[str, str]:
    expected_category = _normalise(row.get(expected_column))
    expected_priority = _normalise(row.get("expected_priority"))
    title = row.get("title", "").strip()
    description = row.get("description", "").strip()

    if not title or not description:
        return _failed_result(
            row,
            status=STATUS_SKIPPED,
            error="Ticket title or description is blank.",
            expected_category=expected_category,
            expected_priority=expected_priority,
        )

    if not expected_category or not expected_priority:
        return _failed_result(
            row,
            status=STATUS_SKIPPED,
            error="Missing expected category or expected priority.",
            expected_category=expected_category,
            expected_priority=expected_priority,
        )

    try:
        result = suggestions.suggest_ticket_with_metrics(
            title,
            description,
            max_attempts=max_attempts,
        )
    except llm.LLMConfigError as exc:
        return _failed_result(
            row,
            status=STATUS_FAILED,
            error=f"Configuration error: {exc}",
            expected_category=expected_category,
            expected_priority=expected_priority,
        )
    except llm.LLMError as exc:
        return _failed_result(
            row,
            status=STATUS_FAILED,
            error=f"Triage request failed: {exc}",
            expected_category=expected_category,
            expected_priority=expected_priority,
        )
    except Exception as exc:  # Keep one bad row from stopping the run.
        return _failed_result(
            row,
            status=STATUS_FAILED,
            error=f"{type(exc).__name__}: {exc}",
            expected_category=expected_category,
            expected_priority=expected_priority,
        )

    predicted_category = result.suggestion.category.value
    predicted_priority = result.suggestion.priority.value

    return {
        "ticket_id": row.get("ticket_id", "").strip(),
        "title": title,
        "description": description,
        "channel": row.get("channel", "").strip(),
        "expected_category": expected_category,
        "predicted_category": predicted_category,
        "category_correct": _bool_text(
            predicted_category == expected_category
        ),
        "expected_priority": expected_priority,
        "predicted_priority": predicted_priority,
        "priority_correct": _bool_text(
            predicted_priority == expected_priority
        ),
        "suggested_reply": result.suggestion.suggested_reply,
        "model": suggestions.model_name(),
        "prompt_version": suggestions.prompt_version(),
        "prompt_tokens": (
            "" if result.prompt_tokens is None else result.prompt_tokens
        ),
        "completion_tokens": (
            "" if result.completion_tokens is None
            else result.completion_tokens
        ),
        "total_tokens": (
            "" if result.total_tokens is None else result.total_tokens
        ),
        "latency_ms": result.latency_ms,
        "status": STATUS_OK,
        "error": "",
    }


def _accuracy(results: list[dict[str, str]], field: str) -> tuple[int, int]:
    """Return (correct, evaluated) for successful requests only."""
    successful = [row for row in results if row["status"] == STATUS_OK]
    correct = sum(1 for row in successful if row[field] == "true")
    return correct, len(successful)


def _percent(correct: int, evaluated: int) -> str:
    if evaluated == 0:
        return "n/a"
    return f"{correct / evaluated * 100:.2f}%"


def _print_summary(
    results: list[dict[str, str]],
    output_path: Path,
    used_proposed_category: bool,
) -> None:
    successful = [row for row in results if row["status"] == STATUS_OK]
    failed = [row for row in results if row["status"] == STATUS_FAILED]
    skipped = [row for row in results if row["status"] == STATUS_SKIPPED]

    category_correct, category_evaluated = _accuracy(
        results, "category_correct"
    )
    priority_correct, priority_evaluated = _accuracy(
        results, "priority_correct"
    )

    latencies = [
        int(row["latency_ms"])
        for row in successful
        if row["latency_ms"] not in {"", None}
    ]
    total_tokens = sum(
        int(row["total_tokens"])
        for row in successful
        if row["total_tokens"] not in {"", None}
    )
    average_latency = (
        f"{sum(latencies) / len(latencies):.0f} ms" if latencies else "n/a"
    )

    print()
    print("AI triage evaluation summary")
    print("----------------------------")
    print(f"Tickets in input       : {len(results)}")
    print(f"Successful requests    : {len(successful)}")
    print(f"Failed requests        : {len(failed)}")
    print(f"Skipped invalid rows   : {len(skipped)}")
    print()
    print(
        "Category accuracy      : "
        f"{category_correct}/{category_evaluated} "
        f"({_percent(category_correct, category_evaluated)})"
    )
    print(
        "Priority accuracy      : "
        f"{priority_correct}/{priority_evaluated} "
        f"({_percent(priority_correct, priority_evaluated)})"
    )
    print("Accuracy denominators exclude failed/skipped rows.")
    print()
    print(f"Average latency        : {average_latency}")
    print(f"Total tokens (success) : {total_tokens}")
    print(f"Results saved to       : {output_path}")

    if failed or skipped:
        print()
        print("Rows without a prediction (not counted as incorrect):")
        for row in failed + skipped:
            print(f"  {row['ticket_id']}: {row['status']} - {row['error']}")

    if used_proposed_category:
        print()
        print(
            "Note: input has no 'expected_category' column; "
            "'proposed_category' was used as the expected category."
        )


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    input_path = args.input.resolve()
    output_path = (args.output or _default_output()).resolve()

    if args.max_attempts < 1:
        print("--max-attempts must be at least 1.", file=sys.stderr)
        return 2

    if not input_path.is_file():
        print(f"Input CSV not found: {input_path}", file=sys.stderr)
        return 2

    output_error = _validate_output_path(input_path, output_path)
    if output_error:
        print(output_error, file=sys.stderr)
        return 2

    with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or []

        try:
            expected_column = _resolve_expected_column(fieldnames)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2

        rows = list(reader)

    validation_errors = _validate_input_rows(
        fieldnames,
        rows,
        expected_column,
    )
    if validation_errors:
        for message in validation_errors:
            print(message, file=sys.stderr)
        return 2

    try:
        llm._require_api_key()
    except llm.LLMConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        print(
            "Set GEMINI_API_KEY before running the evaluation.",
            file=sys.stderr,
        )
        return 2

    results = [
        _evaluate_row(row, expected_column, args.max_attempts)
        for row in rows
    ]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=RESULT_FIELDS,
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(results)

    _print_summary(
        results,
        output_path,
        used_proposed_category=expected_column == "proposed_category",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
