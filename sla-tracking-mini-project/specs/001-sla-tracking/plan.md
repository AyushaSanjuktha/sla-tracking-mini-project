# Implementation Plan: SLA Tracking

**Feature Branch:** `001-sla-tracking`  
**Date:** 2026-12-08  
**Spec:** [`spec.md`](./spec.md)  
**Constitution:** [`.specify/memory/constitution.md`](../../.specify/memory/constitution.md)  
**Input:** Approved feature specification for Day 13 — Spec-Driven Delivery and Mini-Project 1.

## Summary

Add a single calendar-time SLA due date to every ticket, derived from the ticket's original creation time and current priority: 4 hours for high, 24 hours for medium, and 72 hours for low. Expose `due_at` on ticket API responses, add an `overdue` filter to `GET /tickets`, and add `GET /dashboard/sla` for role-scoped SLA counts.

The implementation reuses the existing FastAPI application, SQLAlchemy models, JWT authentication, Alembic migration tree, pytest/TestClient setup, and React SPA. No scheduler, background worker, new database table, or new dependency is required. SLA state is determined from stored timestamps at request time.

## Technical Context

| Area | Existing project choice |
|---|---|
| Backend language | Python 3.12 |
| Backend framework | FastAPI, Pydantic, SQLAlchemy 2.x |
| Database | SQLite by default via `DATABASE_URL`; product database is `ticket_api/ticket_api.db` |
| Migrations | Alembic; product tree is `ticket_api/alembic/`, current head `f9a0bcd2132c` |
| Authentication | JWT HS256 via `ticket_api/auth.py`; `get_current_user` and `require_agent` |
| Backend tests | pytest + FastAPI `TestClient` + in-memory SQLite |
| Frontend | React 19, TypeScript, Vite, React Router 7, Oxlint |
| Frontend API layer | `Day11/ticket-ui/src/api/client.ts` |
| E2E testing | Playwright browser binaries are cached, but `@playwright/test` is not installed locally or globally, and Python Playwright is absent. The runner requires dependency approval. |
| New dependencies | None installed by this plan. The Playwright E2E runner is the only proposed dependency and is gated on approval. |
| Runtime architecture | Single FastAPI process; no queue, scheduler, or worker |
| Time model | UTC; calendar time, weekends count, no business hours or holidays |

### Performance and scale

- SLA policy lookup is constant time.
- `due_at` is stored on the ticket so overdue filtering, pagination, and dashboard counts stay in SQL rather than loading all tickets into Python.
- A composite index on `(status, due_at)` supports overdue and due-soon queries.
- The dashboard uses aggregate SQL queries and returns counts, not ticket lists.

### Constraints

- Only the files listed in this plan may change.
- No changes to `AGENTS.md`, `pyproject.toml`, lockfiles, Day 9–12 exercise code, or existing migrations.
- No separate response-time or resolution-time SLA.
- All timestamps and comparisons use UTC.
- No chart dependency is added. The Playwright E2E runner requires explicit dependency approval and is not installed by this plan.
- Backend changes require unit and API tests. One Playwright E2E test is specified for the mini-project, gated on dependency approval.

## Constitution Check

| Principle | Compliance |
|---|---|
| I. Clean, readable Python | SLA rules live in one focused module; route changes stay small. |
| II. Type hints | Every new or changed Python function has parameter and return types. |
| III. Small, single-purpose functions | Policy calculation, UTC normalization, overdue checks, due-soon checks, and dashboard aggregation are separate helpers. |
| IV. FastAPI and Pydantic conventions | New request parameters use FastAPI `Query`; responses use explicit Pydantic models; handlers use existing dependencies and error handling. |
| V. React and TypeScript conventions | New pages live in `src/pages/`, reusable UI in `src/components/`, all HTTP in `src/api/client.ts`, routes in `src/App.tsx`, explicit types, and no `any`. |
| VI. Authentication and authorization | Every new or changed API remains protected by `get_current_user`; dashboard scope is derived from the authenticated role, not query parameters. |
| VII. No hardcoded secrets | No secret is added. Tests continue to require `JWT_SECRET_KEY` from the environment. |
| VIII. Parameterized SQLAlchemy operations | All queries use SQLAlchemy expressions and bound migration parameters; no user input is interpolated into SQL. |
| IX. Unit and API tests | Pure SLA unit tests live in `test_sla.py`; SLA API tests reuse the existing `client` fixture in `test_api.py`; one Playwright E2E test covers login and dashboard information. |
| X. Review AI-generated code | The implementation will be reviewed against this plan, the spec, and the constitution before acceptance. |
| XI. No new dependencies | No new dependency is installed without approval. The Playwright runner is the only proposed dependency and remains uninstalled pending approval. |

## Complexity Tracking

No constitutional violation or unjustified complexity is introduced. Storing `due_at` is a deliberate denormalization so SQL filtering and dashboard aggregates remain simple and testable without database-specific date arithmetic.

## Design Decisions

### 1. SLA policy

A single policy map drives all calculations:

```text
high   → 4 hours
medium → 24 hours
low    → 72 hours
```

- `due_at = created_at + SLA_HOURS[priority]`
- `created_at` is the original creation time and never changes when priority changes.
- On a priority change, `due_at` is recalculated from the unchanged `created_at` and the new priority.
- Calendar time is used everywhere; weekends are not skipped.
- No response-time or resolution-time SLA is implemented.

### 2. Persisted timestamps

Add two non-null columns to `tickets`:

- `created_at` — original creation time in UTC.
- `due_at` — current SLA deadline in UTC.

`due_at` is derived data but is persisted to keep filtering, pagination totals, and dashboard counts in SQL.

Every ticket creation path MUST populate both `created_at` and `due_at`:

- `POST /tickets` captures one `utc_now()` value and calls a small shared helper in `sla.py` that returns the `created_at` and `due_at` pair.
- `ticket_api/seed.py` calls the same helper, so seeded tickets cannot bypass SLA population.
- The shared helper accepts a clock value and priority, so it is unit tested without `SEED_PASSWORD` or a live database.
- The Alembic backfill sets `created_at` to the migration timestamp and derives `due_at` from that backfilled value and the existing priority.
- There is no other ticket insertion path. Any future insertion path must use the same shared SLA creation helper; creating a `Ticket` without both fields is prohibited.

Every priority change MUST recalculate `due_at` from the original `created_at` and the new priority:

```text
due_at = calculate_due_at(ticket.created_at, new_priority)
```

The existing `PATCH /tickets/{ticket_id}` route is the only priority-change path. A priority change MUST NOT modify `created_at`, reset the SLA clock, or calculate from the change time. Tests MUST verify creation for all three priorities, priority recalculation, and that `created_at` remains unchanged.

No `updated_at`, `first_response_at`, `resolved_at`, `response_due_at`, or `resolution_due_at` is added because those belong to out-of-scope response/resolution SLAs.

### 3. UTC handling

SQLite does not preserve timezone information reliably. The plan therefore:

- Uses a single `utc_now()` clock helper returning a timezone-aware UTC value.
- Stores UTC values in SQLite in a normalized naive UTC form through `to_naive_utc`.
- Serializes `created_at` and `due_at` with an explicit UTC designator (`+00:00`) so the browser does not interpret them as local time.
- Uses the same normalized UTC value for both SQL comparisons and Python boundary checks.

### 4. Overdue definition

A ticket is overdue when both conditions hold:

- `status` is `open` or `in_progress`.
- `due_at < now` using UTC.

Consequences:

- `due_at == now` is not overdue.
- `resolved` and `closed` are never overdue.
- A priority change can make a ticket immediately overdue because the original `created_at` is retained.

### 5. Due-soon definition

A ticket is due soon when all conditions hold:

- `status` is `open` or `in_progress`.
- `due_at >= now`.
- `due_at <= now + 4 hours`.

The boundaries are inclusive. A ticket due exactly now is due soon and not overdue. A ticket due exactly 4 hours from now is due soon. Resolved and closed tickets are never due soon.

### 6. Dashboard counts

`GET /dashboard/sla` returns independent counts. A ticket can contribute to more than one count when its status and due date satisfy multiple definitions.

- `open_count`: status `open` only.
- `open_by_priority`: status `open` only, grouped into `low`, `medium`, and `high`, with all keys present even when zero.
- `overdue_count`: tickets satisfying the overdue definition.
- `due_soon_count`: tickets satisfying the due-soon definition.

Scope:

- Employees: tickets where `ticket.user_id == current_user.id`.
- Agents: all tickets.

No `user_id` query parameter is added to the dashboard.

### 7. Ticket list filter

`GET /tickets` gains one optional boolean query parameter:

- `overdue=true` — only overdue tickets.
- `overdue=false` — only non-overdue tickets.
- omitted — no overdue restriction.

The condition is combined with `status`, `priority`, `assignee_id`, `user_id` (agent only), `limit`, and `offset` using AND semantics. The `total` is counted after every filter is applied and before `limit` and `offset`.

### 8. Migration and backfill

A new Alembic revision, whose parent is `f9a0bcd2132c`, adds `created_at` and `due_at` to `tickets`.

Backfill rules:

1. Capture one UTC migration timestamp when the migration runs.
2. Set every existing ticket's `created_at` to that timestamp.
3. Set every existing ticket's `due_at` to the backfilled `created_at` plus the target for its current priority, defaulting to medium for an unknown legacy value.
4. Make both columns non-null after backfill.
5. Add an index on `(status, due_at)`.

The migration docstring and this plan record that backfilled creation times are approximate and are not the real historical creation times.

SQLite-compatible `batch_alter_table` operations are used for adding and tightening columns.

### 9. API response shape

`TicketRead` gains:

```json
{
  "created_at": "2026-12-08T10:00:00+00:00",
  "due_at": "2026-12-08T14:00:00+00:00"
}
```

`GET /dashboard/sla` returns:

```json
{
  "open_count": 0,
  "overdue_count": 0,
  "due_soon_count": 0,
  "open_by_priority": {
    "low": 0,
    "medium": 0,
    "high": 0
  }
}
```

The API does not return a ticket list from the dashboard.

### 10. Frontend behavior

- `src/api/client.ts` owns all HTTP, including the new dashboard call and the `overdue` query parameter.
- The ticket list and ticket detail page display the SLA due date.
- A reusable `SlaBadge` renders the exact text `Overdue` for overdue tickets. Colour is supplementary, never the only signal.
- The dashboard renders counts and open-by-priority breakdown with loading, empty, and error states.
- The existing frontend does not send an authorization header. Minimal supporting changes are required: `src/api/client.ts` attaches `Authorization: Bearer <token>` from `localStorage`; a small `LoginPage` submits the existing OAuth2 password form to `POST /token` and stores the returned JWT; `App.tsx` redirects unauthenticated users to `/login`; a 401 response clears the stored token. No new backend auth endpoint, token format, session system, or role model is introduced, and `ticket_api/auth.py` remains unchanged.
- The detail page's local status-transition map is aligned with the backend map while the page is being changed, so status actions do not return 409 responses.

### 11. Playwright E2E test

Inspection result: Playwright browser binaries are cached under `%LOCALAPPDATA%\ms-playwright`, but the `@playwright/test` package, local `playwright` binary, global package, and Python Playwright package are absent. The single required E2E test is therefore specified and gated on dependency approval; this plan does not install Playwright or modify `package.json` or `package-lock.json`.

Planned files:

- `Day11/ticket-ui/playwright.config.ts`
- `Day11/ticket-ui/e2e/sla.spec.ts`

Planned test flow:

1. Register a unique employee through the existing `POST /users` endpoint.
2. Log in through the `/login` page using the existing `POST /token` endpoint.
3. Create one high-priority ticket through the authenticated API.
4. Open `/dashboard`.
5. Verify meaningful SLA information: `open_count = 1`, `due_soon_count = 1`, `overdue_count = 0`, and `open_by_priority.high = 1`.

The high-priority ticket is due 4 hours after creation, so it is due soon immediately and remains inside the inclusive 4-hour due-soon window while the dashboard loads. The test uses a unique employee so employee-scoped counts are deterministic and unaffected by other data. Stable `data-testid` attributes or accessible selectors are used for the dashboard values. This is one E2E test, not a full browser test suite.

### 12. No scheduler

No periodic job, Celery worker, cron entry, or database event is introduced. Overdue and due-soon state are evaluated from `due_at` and the current UTC time at request time.

## Project Structure

### Documentation

```text
specs/001-sla-tracking/
├── spec.md      # approved feature specification
└── plan.md      # this implementation plan
```

`tasks.md` is intentionally not created yet.

### Backend

```text
ticket_api/
├── sla.py                                      # NEW: policy, clock, due-date and state helpers
├── models.py                                   # MODIFY: Ticket.created_at, Ticket.due_at
├── schemas.py                                  # MODIFY: SLA fields and dashboard schemas
├── main.py                                     # MODIFY: create/update timestamps, overdue filter, dashboard route
├── seed.py                                     # MODIFY: populate timestamps for seeded tickets
├── alembic/versions/<newrev>_add_sla_tracking.py # NEW: columns, backfill, index
└── tests/
    ├── test_api.py                             # MODIFY: SLA API tests reuse existing client/auth fixtures
    └── test_sla.py                             # NEW: pure unit tests; no database or client fixture
```

### Frontend

```text
Day11/ticket-ui/
├── playwright.config.ts                        # NEW: E2E config; pending Playwright approval
├── e2e/
│   └── sla.spec.ts                             # NEW: one login + dashboard E2E test; pending approval
└── src/
    ├── App.tsx                                 # MODIFY: dashboard/login routes and minimal auth redirect
    ├── api/client.ts                           # MODIFY: auth headers, overdue param, dashboard call, types
    ├── auth/token.ts                           # NEW: token get/set/clear
    ├── components/
    │   ├── SlaBadge.tsx                        # NEW: visible "Overdue" badge
    │   ├── SlaBadge.css                        # NEW: badge styles
    │   ├── TicketCard.tsx                      # MODIFY: due date and badge
    │   └── TicketCard.css                      # MODIFY: SLA metadata styles
    ├── pages/
    │   ├── DashboardPage.tsx                   # NEW: SLA counts and priority grouping
    │   ├── DashboardPage.css                   # NEW: dashboard layout
    │   ├── LoginPage.tsx                       # NEW: obtain JWT through existing POST /token
    │   ├── LoginPage.css                       # NEW: login form styles
    │   ├── TicketListPage.tsx                  # MODIFY: due date/badge and dashboard link
    │   └── TicketDetailPage.tsx                # MODIFY: due date/badge and aligned transitions
    └── utils/sla.ts                            # NEW: shared overdue/badge/date formatting helpers
```

### Unchanged

- `AGENTS.md`
- `.specify/memory/constitution.md`
- `specs/001-sla-tracking/spec.md`
- `pyproject.toml`, `uv.lock`, `requirements.txt`
- `Day11/ticket-ui/package.json`, `package-lock.json`, `vite.config.ts`
- `day09/`, `day10/`, `app/`, `tests/test_service.py`
- Root `alembic/`, root `alembic.ini`
- Existing `ticket_api/alembic/versions/*` migrations
- `ticket_api/db.py`, `ticket_api/auth.py`, `ticket_api/errors.py`
- `ticket_api/openapi.yaml` (stale; not used by runtime, and rewriting it is outside this feature)
- `Day11/ticket-ui/src/App.css` (unused Vite template styling)

`ticket_api/tests/test_api.py` is modified only to add SLA API tests that reuse its existing `client` fixture and authentication helper. No `conftest.py` is created and no duplicate fixtures are introduced. `package.json` and `package-lock.json` remain unchanged unless Playwright dependency approval is explicitly granted later.

## API Contract

### `GET /tickets`

Existing authentication and role scoping remain unchanged.

New query parameter:

| Parameter | Type | Description |
|---|---|---|
| `overdue` | boolean, optional | `true` returns overdue tickets; `false` returns non-overdue tickets; omitted applies no restriction. |

All filters combine with AND. `total` is the count after all filters and before pagination.

### `GET /dashboard/sla`

Requires authentication. Employees are scoped to their own tickets; agents are scoped to all tickets.

Response model:

```text
SlaDashboard
├── open_count: int
├── overdue_count: int
├── due_soon_count: int
└── open_by_priority: PriorityCounts
    ├── low: int
    ├── medium: int
    └── high: int
```

All counts are non-negative integers. All three priority keys are always present.

## Implementation Sequence

### Phase 1 — Policy and data model

1. Add `ticket_api/sla.py` with the policy map, UTC helpers, due-date calculation, shared ticket-SLA creation helper, and pure overdue/due-soon predicates.
2. Add `created_at` and `due_at` to `Ticket` with non-null constraints and the `(status, due_at)` index.
3. Add the Alembic revision with SQLite-safe column additions, backfill, constraint tightening, and index creation.
4. Update `seed.py` so seeded tickets receive `created_at` and `due_at`.

### Phase 2 — API

1. Extend `TicketRead` with `created_at` and `due_at`, serialized with UTC designators.
2. Set timestamps and `due_at` in `create_ticket`.
3. Recalculate `due_at` in `update_ticket` whenever priority changes, using the existing `created_at`.
4. Add the `overdue` query parameter and SQL conditions to `list_tickets`, before the existing count.
5. Add `PriorityCounts` and `SlaDashboard` schemas.
6. Add `GET /dashboard/sla` with role-scoped aggregate queries.

### Phase 3 — Backend tests

1. Add pure unit tests to `ticket_api/tests/test_sla.py`; no database, client, or auth fixture is needed.
2. Add SLA API tests to the existing `ticket_api/tests/test_api.py` so they reuse the existing `client` fixture, `create_user` authentication helper, and inline authenticated ticket-creation pattern. Do not create `conftest.py` and do not duplicate fixtures.
3. Add creation tests for high, medium, and low priority, plus shared-helper tests confirming `created_at` and `due_at` are populated.
4. Add priority-change tests confirming `due_at` is recalculated from the original `created_at` and `created_at` is unchanged.
5. Add tests for overdue filtering, filter composition, filtered totals, dashboard scope and shape, and authentication.
6. Run the full suite and report the result.

### Phase 4 — Frontend

1. Add token storage and the centralized request helper with `Authorization` handling; use only the existing `POST /token` endpoint and JWT.
2. Add `LoginPage` and a minimal redirect in `App.tsx`; do not add a new authentication system.
3. Add `SlaBadge`, `utils/sla.ts`, and due-date display changes to `TicketCard`, `TicketListPage`, and `TicketDetailPage`.
4. Add `DashboardPage` and the `/dashboard` route.
5. Align the detail page's status transitions with the backend.
6. Build, lint, and manually verify loading, empty, error, overdue, and due-soon behaviour.

### Phase 5 — Playwright E2E

1. Request approval to add `@playwright/test` as a frontend dev dependency. Do not install it or modify `package.json` or `package-lock.json` before approval.
2. After approval, add `playwright.config.ts` and `e2e/sla.spec.ts`.
3. Run the one E2E test covering login, the SLA dashboard, and meaningful SLA counts.

## Testing Plan

### Unit tests — `ticket_api/tests/test_sla.py`

These tests are pure and do not use the database or `client` fixture.

- High priority produces a 4-hour due date.
- Medium priority produces a 24-hour due date.
- Low priority produces a 72-hour due date.
- Priority changes recalculate from the original `created_at`, not from the change time.
- A ticket due exactly now is not overdue.
- A ticket one microsecond past due is overdue.
- Resolved and closed tickets are never overdue.
- A ticket due exactly now is due soon when `open` or `in_progress`.
- A ticket due exactly 4 hours from now is due soon.
- A ticket due more than 4 hours from now is not due soon.
- Resolved and closed tickets are never due soon.
- UTC normalization keeps comparisons stable.
- The shared ticket-SLA creation helper populates `created_at` and `due_at` from a supplied clock value and priority.

### API tests — added to existing `ticket_api/tests/test_api.py`

These tests reuse the existing `client` fixture and `create_user` authentication helper. The existing suite has no ticket-creation fixture; tests continue using the same authenticated inline `client.post("/tickets", ...)` pattern. No `conftest.py` and no duplicate fixtures are introduced.

- Creating a high-, medium-, and low-priority ticket returns non-null `created_at` and `due_at`.
- `due_at` equals `created_at` plus the priority target for every priority.
- Every ticket creation path populates both fields; seed construction is covered by its helper test, and migration backfill is verified against a database copy.
- Changing priority recalculates `due_at` from the original `created_at`.
- Changing priority does not change `created_at`.
- Changing priority can immediately make a ticket overdue when the original `created_at` is old enough.
- `GET /tickets?overdue=true` returns only overdue tickets.
- `GET /tickets?overdue=false` returns all non-overdue tickets, including resolved/closed tickets whose due dates have passed.
- A ticket due exactly now is not returned by `overdue=true`.
- `overdue` combines with `status`, `priority`, and `assignee_id` using AND semantics.
- `total` is calculated after filters and before pagination.
- Employees see only their own tickets and dashboard counts.
- Agents see all tickets and dashboard counts.
- Dashboard response contains `open_count`, `overdue_count`, `due_soon_count`, and all three `open_by_priority` keys.
- `open_count` and `open_by_priority` count only status `open`.
- `in_progress` tickets do not contribute to `open_count` or `open_by_priority`.
- Due-soon boundaries are inclusive at now and at 4 hours.
- Resolved and closed tickets do not contribute to overdue or due-soon counts.
- Unauthenticated requests to `/tickets` and `/dashboard/sla` return 401.

### Playwright E2E — one required test, pending dependency approval

Inspection found cached Playwright browsers but no installed runner. The E2E test is part of the testing plan but must not be installed or run until `@playwright/test` is approved. Add `Day11/ticket-ui/e2e/sla.spec.ts` and `Day11/ticket-ui/playwright.config.ts` only after approval.

The single test:

1. Registers a unique employee through the existing `POST /users` endpoint.
2. Logs in through `/login` using the existing `POST /token` endpoint.
3. Creates one high-priority ticket through the authenticated API.
4. Opens `/dashboard`.
5. Asserts `open_count = 1`, `due_soon_count = 1`, `overdue_count = 0`, and `open_by_priority.high = 1`.

The unique employee keeps employee-scoped counts deterministic. The high-priority ticket is due in 4 hours, so it is inside the inclusive due-soon window when the dashboard loads. The test uses stable `data-testid` values or accessible selectors.

The E2E runbook starts the FastAPI backend and Vite frontend before the test. Playwright uses `http://localhost:5173` as its base URL. The backend must run with a test `DATABASE_URL` and `JWT_SECRET_KEY`; no seeded data is required because the test creates its own user and ticket.

### Frontend verification

No frontend unit-test framework is installed and none is added. The required Playwright E2E test is gated on dependency approval. Until then, verification is:

- `npm run build` — TypeScript compilation and production build.
- `npm run lint` — Oxlint.
- Manual checks with employee and agent accounts:
  - ticket list shows due date;
  - overdue ticket shows the exact text `Overdue`;
  - ticket detail shows due date;
  - dashboard shows counts and priority grouping;
  - dashboard shows loading, empty, and error states;
  - login and expired-token handling work.

## Migration and Backfill Procedure

1. Back up or copy the SQLite database before running the migration.
2. Run from the repository root:

```powershell
uv run alembic -c ticket_api/alembic.ini upgrade head
```

3. Verify every ticket has non-null `created_at` and `due_at`.
4. Verify `due_at` equals the backfilled `created_at` plus the priority target.
5. Verify the migration is reversible with a downgrade on a copy.

The timestamp captured during the migration is an approximate creation time for pre-existing tickets. The real historical creation times are unavailable because the old schema did not store them.

## Risks and Assumptions

1. **`/plan` availability:** The Spec Kit `/plan` command is not installed as a callable command in this workspace. This plan follows the equivalent planning workflow manually.
2. **Frontend authentication gap:** The existing UI does not send a JWT. Minimal token storage, a login page using the existing `POST /token`, and a redirect in `App.tsx` are required. No new authentication system, token format, or backend auth change is introduced.
3. **Approximate backfill:** Existing ticket creation times are unavailable and will be approximated by the migration timestamp as required by the spec.
4. **SQLite timezone behaviour:** Timestamps are stored in normalized naive UTC and serialized with an explicit UTC offset. This is an implementation detail, not a change to the UTC requirement.
5. **Status transition drift:** The detail page currently offers transitions the API rejects. The plan aligns the page with the API while the page is being modified.
6. **Playwright is not installed:** Browser binaries are cached, but `@playwright/test` is absent locally and globally, and Python Playwright is absent. The required E2E test cannot run until dependency approval; no install or dependency-file change occurs in this stage.
7. **Backend test fixtures:** The existing `client` fixture and `create_user` helper are local to `ticket_api/tests/test_api.py`. SLA API tests are added to that module to reuse them. No `conftest.py` is created and no duplicate fixtures are introduced.
8. **Environment:** Running the backend or full test suite still requires `JWT_SECRET_KEY` with at least 32 characters. Seeding still requires `SEED_PASSWORD`.
9. **Seed data:** `seed.py` is updated because the new non-null columns must be populated for the development seed to keep working. The shared SLA creation helper is tested directly.
10. **OpenAPI file:** `ticket_api/openapi.yaml` is stale and not used by the runtime. The approved spec and this plan are the contract for this feature; the file is left unchanged unless a later task requests a contract-file update.
11. **No separate SLA types:** Only the single priority-based due date is implemented. Response-time and resolution-time SLAs remain out of scope.

## Verification Commands

Backend tests, from the repository root:

```powershell
$env:JWT_SECRET_KEY = "<at-least-32-character-test-secret>"
uv run pytest -q
```

Backend development server:

```powershell
uv run uvicorn ticket_api.main:app --reload
```

Product migration, from the repository root:

```powershell
uv run alembic -c ticket_api/alembic.ini upgrade head
```

Frontend:

```powershell
cd Day11/ticket-ui
npm run build
npm run lint
npm run dev
```

Playwright E2E, **only after `@playwright/test` is approved and installed**:

```powershell
cd Day11/ticket-ui
npx playwright test e2e/sla.spec.ts
```

## Out of Scope

- Separate response-time SLAs.
- Separate resolution-time SLAs.
- Business-hours calculations.
- Holiday calendars.
- Email or notification delivery.
- Background scheduling or escalation jobs.
- Changes to Day 9–12 exercise code.
- New Python or JavaScript dependencies without explicit approval.
- Installing Playwright or modifying `package.json` or `package-lock.json` in this stage.
- Creating `conftest.py` or duplicate test fixtures.
- `tasks.md` generation in this stage.
