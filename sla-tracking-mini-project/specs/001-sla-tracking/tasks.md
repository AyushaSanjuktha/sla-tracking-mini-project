# Tasks: SLA Tracking

**Feature Branch:** `001-sla-tracking`  
**Date:** 2026-12-08  
**Spec:** [`spec.md`](./spec.md)  
**Plan:** [`plan.md`](./plan.md)  
**Constitution:** [`.specify/memory/constitution.md`](../../.specify/memory/constitution.md)

## Task Rules

- Implement tasks in order unless a dependency is explicitly satisfied.
- Change only the files listed on each task.
- Reuse the existing `client` fixture and `create_user` authentication helper in `ticket_api/tests/test_api.py`. Do not create `conftest.py` and do not duplicate fixtures.
- Every new or changed Python function must have complete type hints.
- Every backend behavior change must have a unit or API test before the phase is complete.
- Use UTC and calendar time everywhere. Weekends count; business hours and holidays are out of scope.
- Do not add dependencies without explicit approval. Playwright is the only proposed dependency and is handled by its own approval-gated task.
- Run the relevant verification for every task and report failures accurately.

## Phase 1 — SLA policy helpers

### Task 1 — Add pure SLA policy helpers and their unit tests

- **Files created:**
  - `ticket_api/sla.py`
  - `ticket_api/tests/test_sla.py`
- **Implement:**
  - Add a pure `ticket_api/sla.py` module with no FastAPI, SQLAlchemy, or database imports.
  - Add the policy map `SLA_HOURS` with high = 4 hours, medium = 24 hours, and low = 72 hours.
  - Add `utc_now() -> datetime` returning a timezone-aware UTC clock value.
  - Add UTC normalization helpers that produce a stable naive UTC value for SQLite storage and comparisons while preserving an aware UTC value for serialization.
  - Add `calculate_due_at(created_at: datetime, priority: str) -> datetime` using the original `created_at` and the priority target.
  - Add a shared creation helper that accepts a supplied clock value and priority and returns the `created_at` and `due_at` pair. Both values must be populated by this helper.
  - Add a pure overdue predicate: status is `open` or `in_progress`, and `due_at < now`. A ticket due exactly now is not overdue.
  - Add a pure due-soon predicate: status is `open` or `in_progress`, `due_at >= now`, and `due_at <= now + 4 hours`. Boundaries are inclusive.
  - Resolved and closed tickets must never be overdue or due soon.
  - Add unit tests in `ticket_api/tests/test_sla.py` covering:
    - high, medium, and low due-date targets;
    - recalculation from the original `created_at` after a priority change;
    - exact-now not overdue and one microsecond past due overdue;
    - resolved and closed tickets never overdue;
    - exact-now due soon and exact 4 hours due soon;
    - more than 4 hours from now not due soon;
    - resolved and closed tickets never due soon;
    - UTC normalization stability;
    - a weekend-spanning calculation proving weekends count;
    - the shared creation helper populating both fields from the supplied clock value.
  - Do not add database columns, migrations, routes, or frontend code in this task.
- **Depends on:** None. This is the first task.
- **Verify:**
  - Run `uv run pytest -q ticket_api/tests/test_sla.py`.
  - Confirm the focused SLA unit tests pass without a database, authentication fixtures, `DATABASE_URL`, `JWT_SECRET_KEY`, or `SEED_PASSWORD`.
  - Run `uv run pytest -q` to confirm the existing suite still passes. The full backend suite may require `JWT_SECRET_KEY`.

## Phase 2 — Database model and migration

### Task 2 — Persist SLA timestamps in the model and all creation paths

- **Files modified:**
  - `ticket_api/models.py`
  - `ticket_api/main.py` (`create_ticket` only)
  - `ticket_api/seed.py`
- **Implement:**
  - Add `created_at` and `due_at` to `Ticket` as non-null `DateTime` columns with complete type hints.
  - Add the composite index on `(status, due_at)` through the model's table arguments.
  - In `create_ticket`, capture one UTC clock value and call the shared creation helper from Task 1 so both `created_at` and `due_at` are stored.
  - In `seed.py`, use the same shared creation helper for every seeded ticket so seed data cannot bypass SLA population.
  - Do not change `update_ticket` in this task; priority recalculation is Task 5.
- **Depends on:** Task 1.
- **Verify:**
  - Run `uv run pytest -q` with `JWT_SECRET_KEY` set to an at-least-32-character test value.
  - Confirm the existing suite still passes.
  - Confirm a newly created or seeded `Ticket` has non-null `created_at` and `due_at`.

### Task 3 — Add the Alembic migration and backfill

- **Files created:**
  - `ticket_api/alembic/versions/<newrev>_add_sla_tracking.py`
- **Implement:**
  - Add a migration whose parent is `f9a0bcd2132c`.
  - Add `created_at` and `due_at` to `tickets` using SQLite-compatible `batch_alter_table` operations.
  - Capture one UTC migration timestamp and backfill every existing ticket's `created_at` with it.
  - Backfill every existing ticket's `due_at` from the backfilled `created_at` and the current priority, using the shared policy helper or an identical policy map if the Alembic import path cannot resolve it.
  - Default an unknown legacy priority to medium, matching the plan.
  - Tighten both columns to non-null after backfill.
  - Add the index on `(status, due_at)`.
  - Implement a complete downgrade that drops the index and both columns.
  - State in the migration docstring that backfilled creation times are approximate and are not the real historical creation times.
- **Depends on:** Task 2.
- **Verify:**
  - Run `uv run pytest -q` and confirm the model and application remain consistent.
  - Identify the normal project database path and record it so it can be protected.
  - Create an explicit copy of a SQLite database for migration verification and set `DATABASE_URL` to that copy for every Alembic command.
  - Before running either upgrade or downgrade, resolve and print the database path Alembic will use, and confirm it is the copied database rather than the normal project database such as `ticket_api/ticket_api.db`.
  - Run `uv run alembic -c ticket_api/alembic.ini upgrade head` against the copied database only.
  - Confirm no ticket in the copy has a null `created_at` or `due_at`.
  - Confirm `due_at = created_at + SLA_HOURS[priority]` for every backfilled ticket in the copy.
  - Run the downgrade against the copied database, confirm both columns and the index are removed, then upgrade the copy again and confirm success.
  - Never run migration verification against the normal project database.
  - Do not modify any existing migration.

## Phase 3 — Backend API

### Task 4 — Extend the ticket response schema with SLA timestamps

- **Files modified:**
  - `ticket_api/schemas.py`
- **Implement:**
  - Add `created_at: datetime` and `due_at: datetime` to `TicketRead`.
  - Serialize both timestamps with an explicit UTC designator (`+00:00`) so clients do not interpret them as local time.
  - Preserve `from_attributes=True` and all existing ticket response fields.
  - Do not expose ORM models directly as API contracts.
- **Depends on:** Task 2.
- **Verify:**
  - Run `uv run pytest -q` and confirm the existing suite still passes.
  - Confirm a ticket API response includes `created_at` and `due_at` with a UTC offset.

### Task 5 — Recalculate `due_at` when priority changes

- **Files modified:**
  - `ticket_api/main.py` (`update_ticket` only)
- **Implement:**
  - When a priority change is applied, recalculate `due_at` from the ticket's original `created_at` and the new priority.
  - Never modify `created_at`, reset the SLA clock, or calculate from the time of the priority change.
  - Keep the existing authorization, assignment, and status-transition behavior unchanged.
  - Keep the route handler thin by delegating the calculation to `ticket_api.sla`.
- **Depends on:** Tasks 2 and 3.
- **Verify:**
  - Run `uv run pytest -q` and confirm the existing suite still passes.
  - Confirm a priority change updates `due_at` while `created_at` remains unchanged. Full assertions are added in Task 9.

### Task 6 — Add the `overdue` filter to `GET /tickets`

- **Files modified:**
  - `ticket_api/main.py` (`list_tickets` only)
- **Implement:**
  - Add an optional boolean query parameter `overdue`.
  - `overdue=true` returns only tickets whose status is `open` or `in_progress` and whose `due_at` is earlier than the current UTC time.
  - `overdue=false` returns all non-overdue tickets, including resolved or closed tickets whose due dates have passed.
  - An omitted `overdue` parameter applies no overdue restriction.
  - Combine the condition with `status`, `priority`, `assignee_id`, `user_id`, `limit`, and `offset` using AND semantics.
  - Calculate `total` after every filter and before pagination.
  - Use SQLAlchemy expressions and the normalized UTC clock value; do not interpolate user input into SQL.
- **Depends on:** Tasks 1, 2, and 3.
- **Verify:**
  - Run `uv run pytest -q` and confirm the existing suite still passes.
  - Confirm the filtered total is computed after the new condition. Full assertions are added in Task 10.

### Task 7 — Add dashboard schemas and `GET /dashboard/sla`

- **Files modified:**
  - `ticket_api/schemas.py`
  - `ticket_api/main.py`
- **Implement:**
  - Add `PriorityCounts` with explicit `low`, `medium`, and `high` integer fields.
  - Add `SlaDashboard` with `open_count`, `overdue_count`, `due_soon_count`, and `open_by_priority`.
  - Add `GET /dashboard/sla`, protected by the existing `get_current_user` dependency.
  - Scope employees to their own tickets and agents to all tickets. Do not add a `user_id` query parameter.
  - Count `open_count` and `open_by_priority` from status `open` only.
  - Include all three priority keys even when a count is zero.
  - Count overdue tickets using the approved overdue definition.
  - Count due-soon tickets using the approved inclusive definition and exclude resolved and closed tickets.
  - Return counts only, not a ticket list.
  - Use aggregate SQL queries and keep the route handler thin.
- **Depends on:** Tasks 2, 3, and 6.
- **Verify:**
  - Run `uv run pytest -q` and confirm the existing suite still passes.
  - Confirm `GET /dashboard/sla` requires authentication and returns the required response shape. Full assertions are added in Task 11.

## Phase 4 — Backend tests

### Task 8 — Add API tests for creation timestamps and due-date math

- **Files modified:**
  - `ticket_api/tests/test_api.py`
- **Implement:**
  - Reuse the existing `client` fixture and authenticated `create_user` helper.
  - Do not create `conftest.py` and do not duplicate fixtures.
  - Add tests that creating high-, medium-, and low-priority tickets returns non-null `created_at` and `due_at`.
  - Assert `due_at` equals `created_at` plus 4, 24, or 72 hours for the matching priority.
  - Assert the API response serializes both timestamps with a UTC offset.
  - Cover the seed construction path through the shared helper test already added in Task 1; do not require `SEED_PASSWORD` in the API tests.
- **Depends on:** Tasks 2, 3, and 4.
- **Verify:**
  - Run the focused new tests with `uv run pytest -q ticket_api/tests/test_api.py`.
  - Confirm every new assertion passes without adding fixtures.

### Task 9 — Add API tests for priority recalculation

- **Files modified:**
  - `ticket_api/tests/test_api.py`
- **Implement:**
  - Reuse the existing `client` fixture and `create_user` helper.
  - Add a low-to-high test: the new `due_at` is the original `created_at` plus 4 hours.
  - Add a high-to-medium test: the new `due_at` is the original `created_at` plus 24 hours.
  - Add a test where the original `created_at` is old enough that the priority change makes the ticket immediately overdue.
  - Assert `created_at` is unchanged by the priority change.
  - Do not add duplicate fixtures.
- **Depends on:** Tasks 3 and 5.
- **Verify:**
  - Run the focused new tests with `uv run pytest -q ticket_api/tests/test_api.py`.
  - Confirm all three recalculation behaviors pass.

### Task 10 — Add API tests for overdue filtering, composition, and totals

- **Files modified:**
  - `ticket_api/tests/test_api.py`
- **Implement:**
  - Reuse the existing `client` fixture and `create_user` helper.
  - Add tests for `GET /tickets?overdue=true` returning only overdue tickets.
  - Add tests for `GET /tickets?overdue=false` returning non-overdue tickets, including resolved and closed tickets whose due dates have passed.
  - Add a test that a ticket due exactly now is not returned by `overdue=true`.
  - Add tests combining `overdue` with `status`, `priority`, and `assignee_id` using AND semantics.
  - Add a test that `total` is calculated after all filters and before `limit` and `offset`.
  - Do not add duplicate fixtures.
- **Depends on:** Tasks 3 and 6.
- **Verify:**
  - Run the focused new tests with `uv run pytest -q ticket_api/tests/test_api.py`.
  - Confirm the returned ticket sets and totals match the approved definitions.

### Task 11 — Add API tests for dashboard scope, shape, boundaries, and authentication

- **Files modified:**
  - `ticket_api/tests/test_api.py`
- **Implement:**
  - Reuse the existing `client` fixture, authenticated `create_user` helper, and existing role-mutation pattern.
  - Add tests that employees see only their own dashboard counts and agents see all counts.
  - Assert the response contains `open_count`, `overdue_count`, `due_soon_count`, and all three `open_by_priority` keys.
  - Assert `open_count` and `open_by_priority` count status `open` only.
  - Assert `in_progress` tickets do not contribute to `open_count` or `open_by_priority`.
  - Assert due-soon boundaries are inclusive at now and at exactly 4 hours.
  - Assert resolved and closed tickets do not contribute to overdue or due-soon counts.
  - Assert an unauthenticated request to `/dashboard/sla` returns 401.
  - Do not add duplicate fixtures.
- **Depends on:** Tasks 3 and 7.
- **Verify:**
  - Run the focused new tests with `uv run pytest -q ticket_api/tests/test_api.py`.
  - Confirm counts, scope, boundaries, and authentication all match the specification.

### Task 12 — Run the full backend suite and report the result

- **Files modified:** None. Verification only.
- **Implement:**
  - Run the complete backend test suite after all backend changes.
  - Report the pass/fail result accurately, including the expected `httpx` or `starlette.testclient` deprecation warning.
- **Depends on:** Tasks 1 through 11.
- **Verify:**
  - Run `$env:JWT_SECRET_KEY = "<at-least-32-character-test-secret>"; uv run pytest -q`.
  - Confirm every test passes and report the exact summary.

## Phase 5 — Frontend authentication

### Task 13 — Add token storage and authenticated API requests

- **Files created:**
  - `Day11/ticket-ui/src/auth/token.ts`
- **Files modified:**
  - `Day11/ticket-ui/src/api/client.ts`
- **Implement:**
  - Add typed token get, set, and clear helpers backed by `localStorage`.
  - Add one centralized request helper in `src/api/client.ts` that attaches `Authorization: Bearer <token>` when a token exists.
  - On a 401 response, clear the stored token and surface an authentication error.
  - Add a typed login function that submits the existing OAuth2 password form to `POST /token` and stores the returned JWT.
  - Route existing ticket and comment requests through the centralized helper.
  - Do not add a new backend auth endpoint, token format, session system, or role model.
- **Depends on:** None for backend changes; uses the existing `POST /token` and JWT implementation.
- **Verify:**
  - Run `npm run build` in `Day11/ticket-ui`.
  - Run `npm run lint` in `Day11/ticket-ui`.
  - Confirm no component calls `fetch` directly.

### Task 14 — Add the login page and minimal authentication redirect

- **Files created:**
  - `Day11/ticket-ui/src/pages/LoginPage.tsx`
  - `Day11/ticket-ui/src/pages/LoginPage.css`
- **Files modified:**
  - `Day11/ticket-ui/src/App.tsx`
- **Implement:**
  - Add a `LoginPage` with accessible email and password labels.
  - Submit the existing OAuth2 password form through the centralized API client and `POST /token`.
  - Store the returned JWT and navigate to the ticket list after a successful login.
  - Show a clear error message for invalid credentials.
  - Add the `/login` route in `App.tsx`.
  - Redirect unauthenticated users to `/login` with a minimal guard implemented directly in `App.tsx`.
  - Do not add `RequireAuth.tsx`, a new authentication system, or client-side authorization as a security control.
- **Depends on:** Task 13.
- **Verify:**
  - Run `npm run build` and `npm run lint` in `Day11/ticket-ui`.
  - Manually verify login succeeds with a valid account and fails cleanly with invalid credentials.
  - Manually verify an unauthenticated visit redirects to `/login`.

## Phase 6 — SLA UI and dashboard

### Task 15 — Add shared SLA UI helpers and the overdue badge

- **Files created:**
  - `Day11/ticket-ui/src/utils/sla.ts`
  - `Day11/ticket-ui/src/components/SlaBadge.tsx`
  - `Day11/ticket-ui/src/components/SlaBadge.css`
- **Implement:**
  - Add explicit TypeScript types and helpers for reading `created_at` and `due_at`, determining overdue state, and formatting the due date for display.
  - Keep the frontend overdue rule consistent with the backend: `open` or `in_progress`, and `due_at < now`.
  - Add a reusable `SlaBadge` that renders the exact text `Overdue` for overdue tickets.
  - Ensure overdue status is never communicated by colour alone; include the text and an accessible label.
  - Do not use `any`.
- **Depends on:** Task 4 for the API fields; no backend code changes.
- **Verify:**
  - Run `npm run build` and `npm run lint` in `Day11/ticket-ui`.
  - Confirm the badge renders the exact text `Overdue`.

### Task 16 — Display the SLA due date and badge in the ticket card

- **Files modified:**
  - `Day11/ticket-ui/src/components/TicketCard.tsx`
  - `Day11/ticket-ui/src/components/TicketCard.css`
- **Implement:**
  - Add typed `createdAt` and `dueAt` props to `TicketCard`.
  - Display the SLA due date using the helper from Task 15.
  - Render `SlaBadge` only when the ticket is overdue.
  - Preserve the existing title, description, priority, and status display.
  - Add styles that keep the SLA metadata readable without relying on colour alone.
- **Depends on:** Task 15.
- **Verify:**
  - Run `npm run build` and `npm run lint` in `Day11/ticket-ui`.
  - Manually confirm the card shows the due date and the exact `Overdue` badge when applicable.

### Task 17 — Display SLA data in the ticket list

- **Files modified:**
  - `Day11/ticket-ui/src/pages/TicketListPage.tsx`
  - `Day11/ticket-ui/src/api/client.ts`
- **Implement:**
  - Add `created_at` and `due_at` to the ticket list type.
  - Pass the SLA fields to every `TicketCard`.
  - Add the optional `overdue` boolean to the `getTickets` parameter type and query string, defaulting to omitted when not requested.
  - Preserve the existing loading, empty, error, filtering, and pagination behavior.
  - Do not add a new list filter UI unless it is required by the approved plan.
- **Depends on:** Tasks 13, 15, and 16.
- **Verify:**
  - Run `npm run build` and `npm run lint` in `Day11/ticket-ui`.
  - Manually confirm every listed ticket shows its SLA due date and overdue tickets show `Overdue`.

### Task 18 — Display SLA data in the ticket detail page

- **Files modified:**
  - `Day11/ticket-ui/src/pages/TicketDetailPage.tsx`
- **Implement:**
  - Add `created_at` and `due_at` to the detail ticket type.
  - Display the SLA due date and render `SlaBadge` for overdue tickets.
  - Do not change the status-transition map or add status-transition alignment work in this task.
  - Preserve the existing comments, loading, and error behavior.
- **Depends on:** Task 15.
- **Verify:**
  - Run `npm run build` and `npm run lint` in `Day11/ticket-ui`.
  - Manually confirm the detail page shows the SLA due date and the exact `Overdue` badge when applicable.

### Task 19 — Add the SLA dashboard page and route

- **Files created:**
  - `Day11/ticket-ui/src/pages/DashboardPage.tsx`
  - `Day11/ticket-ui/src/pages/DashboardPage.css`
- **Files modified:**
  - `Day11/ticket-ui/src/api/client.ts`
  - `Day11/ticket-ui/src/App.tsx`
- **Implement:**
  - Add typed `PriorityCounts` and `SlaDashboard` frontend types.
  - Add an authenticated `getSlaDashboard` request to `src/api/client.ts` for `GET /dashboard/sla`.
  - Build a `DashboardPage` that shows open, overdue, and due-soon counts plus the open-by-priority breakdown.
  - Render loading, empty, and error states.
  - Add stable `data-testid` attributes for the E2E assertions, including open count, overdue count, due-soon count, and the high-priority count.
  - Add the `/dashboard` route in `App.tsx`. This task owns adding the dashboard navigation link from the ticket list.
  - Do not add a chart dependency.
- **Depends on:** Tasks 7, 13, and 15.
- **Verify:**
  - Run `npm run build` and `npm run lint` in `Day11/ticket-ui`.
  - Manually verify all counts, the priority breakdown, and loading, empty, and error states.

### Task 20 — Verify the frontend build, lint, and SLA behavior

- **Files modified:** None expected. Only files already listed in Tasks 13 through 19 may be adjusted if verification finds a defect.
- **Implement:**
  - Run the frontend build and lint after all frontend changes.
  - Manually verify the required UI behavior with employee and agent accounts.
- **Depends on:** Tasks 13 through 19.
- **Verify:**
  - Run `npm run build` and `npm run lint` in `Day11/ticket-ui`.
  - Manually confirm:
    - login and expired-token handling work;
    - the ticket list shows the SLA due date;
    - an overdue ticket shows the exact text `Overdue`;
    - the ticket detail page shows the SLA due date;
    - the dashboard shows counts and priority grouping;
    - the dashboard shows loading, empty, and error states.
  - Report the results.

## Phase 7 — Playwright E2E test

### Task 21 — Add the Playwright test dependency with explicit approval

- **Files potentially modified only after approval:**
  - `Day11/ticket-ui/package.json`
  - `Day11/ticket-ui/package-lock.json`
- **Implement:**
  - Ask for explicit approval before installing any dependency.
  - If approval is not granted, stop and leave both package files unchanged.
  - If approval is granted, add `@playwright/test` as a frontend dev dependency using the existing package manager.
  - Reuse the already cached Playwright browser binaries; do not install browsers unless the approved runner requires it.
  - Do not add any other dependency.
- **Depends on:** Tasks 14 and 19 for the login page and dashboard, plus explicit user approval.
- **Verify:**
  - Before approval, confirm `package.json` and `package-lock.json` are unchanged.
  - After approval, run `npm ls @playwright/test` in `Day11/ticket-ui` and confirm it resolves.
  - Confirm only the approved dependency changed.

### Task 22 — Add the Playwright configuration and the single E2E test

- **Files created:**
  - `Day11/ticket-ui/playwright.config.ts`
  - `Day11/ticket-ui/e2e/sla.spec.ts`
- **Implement:**
  - Configure Playwright with `http://localhost:5173` as the base URL and the E2E directory as the test directory.
  - Add exactly one E2E test that:
    1. registers a unique employee through the existing `POST /users` endpoint;
    2. logs in through the `/login` page using the existing `POST /token` flow;
    3. creates one high-priority ticket through the authenticated API;
    4. opens `/dashboard`;
    5. asserts `open_count = 1`, `due_soon_count = 1`, `overdue_count = 0`, and `open_by_priority.high = 1`.
  - Use a unique employee so employee-scoped counts are deterministic.
  - Use the stable `data-testid` values from Task 19 or accessible selectors.
  - Do not create a broader browser test suite.
- **Depends on:** Task 21 approval and installation.
- **Verify:**
  - Run `npx playwright test --list` in `Day11/ticket-ui` and confirm exactly one test is discovered.
  - Confirm the test file covers login, the dashboard, and meaningful SLA counts.

### Task 23 — Run the Playwright E2E test

- **Files modified:** None expected. If a selector or timing defect is found, adjust only `Day11/ticket-ui/e2e/sla.spec.ts`.
- **Implement:**
  - Start the FastAPI backend with a test `DATABASE_URL` and `JWT_SECRET_KEY`.
  - Start the Vite frontend with `VITE_API_URL` pointing at the backend.
  - Run the single E2E test against the running application.
  - No seeded data is required because the test creates its own user and ticket.
- **Depends on:** Task 22.
- **Verify:**
  - Run `npx playwright test e2e/sla.spec.ts` in `Day11/ticket-ui`.
  - Confirm the test passes with the four expected SLA values.
  - Report the command, result, and any skipped or blocked reason.

## Phase 8 — Final verification

### Task 24 — Run the full feature verification and report results

- **Files modified:** None. Verification and reporting only.
- **Implement:**
  - Verify that only the files approved in the plan were changed.
  - Verify that `AGENTS.md`, the constitution, the spec, existing migrations, Day 9–12 exercise code, and dependency files were not changed outside the approved Playwright task.
  - Verify the migration backfill documentation states that historical creation times are approximate.
  - Report the final status of every phase.
- **Depends on:** Tasks 1 through 23.
- **Verify:**
  - Run `$env:JWT_SECRET_KEY = "<at-least-32-character-test-secret>"; uv run pytest -q` from the repository root.
  - Run the migration upgrade on a copied SQLite database and confirm all tickets have non-null `created_at` and `due_at`.
  - Run `npm run build` and `npm run lint` in `Day11/ticket-ui`.
  - Run the Playwright E2E test only if Task 21 was explicitly approved and completed.
  - Report exact commands, pass/fail results, and any approved deviation.
