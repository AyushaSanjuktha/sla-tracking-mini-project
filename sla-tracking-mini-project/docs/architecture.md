# Architecture — Employee Support Ticket Management System

## 1. Project overview

This repository contains an Employee Support Ticket Management System:

- **Backend:** FastAPI with SQLAlchemy 2.x, Pydantic, SQLite, JWT authentication,
  and Alembic migrations.
- **Frontend:** React 19 with TypeScript, Vite, React Router, and `oxlint`.
- **SLA tracking:** currently limited to pure policy helpers and unit tests. The
  helpers are not yet connected to models, schemas, migrations, or API routes.

The current application is `ticket_api/` plus `Day11/ticket-ui/`. Other top-level
Python folders are older learning code.

## 2. Backend structure and responsibilities

All backend code lives under `ticket_api/`. It is a namespace package (there is no
`ticket_api/__init__.py`); imports work because the repository root is on
`sys.path`.

| File | Responsibility |
|---|---|
| `ticket_api/main.py` | Creates the FastAPI `app`, configures CORS for `http://localhost:5173`, and defines every API route, the login endpoint, status-transition rules, and inline authorization checks. |
| `ticket_api/db.py` | SQLAlchemy engine, `Base`, `SessionLocal`, and the `get_db` dependency. `DATABASE_URL` defaults to `sqlite:///./ticket_api/ticket_api.db`. |
| `ticket_api/models.py` | SQLAlchemy models for users, tickets, and comments. |
| `ticket_api/schemas.py` | Pydantic request/response models and the ticket status/priority enums. |
| `ticket_api/auth.py` | Password hashing, JWT creation/decoding, `get_current_user`, and `require_agent`. |
| `ticket_api/errors.py` | Custom exceptions and RFC 7807 “Problem Details” exception handlers. |
| `ticket_api/sla.py` | Pure SLA policy helpers (no FastAPI, SQLAlchemy, or database imports). |
| `ticket_api/seed.py` | Seed-data construction path. |
| `ticket_api/openapi.yaml` | OpenAPI document. |
| `ticket_api/alembic/` | Active Alembic migration environment and versions. |
| `ticket_api/tests/` | Backend API and SLA unit tests. |

## 3. Frontend structure and responsibilities

The frontend lives under `Day11/ticket-ui/` and uses React 19, TypeScript, Vite,
React Router 7, and `oxlint`.

| Path | Responsibility |
|---|---|
| `src/App.tsx` | Application routes: `/`, `/new`, `/tickets/:id`, and a `*` not-found route. |
| `src/pages/` | Page-level components: `TicketListPage`, `CreateTicketPage`, `TicketDetailPage`. |
| `src/components/` | Reusable UI: `TicketCard`, `TicketFilter`, `TicketForm`, `TicketList`. |
| `src/api/client.ts` | All frontend HTTP calls: `getTickets`, `createTicket`, `getTicket`, `updateTicket`, `getComments`, `createComment`. |
| `src/main.tsx` | React entry point. |
| `.env` / `.env.example` | `VITE_API_URL`, currently `http://localhost:8000`. |

The API base URL comes from `import.meta.env.VITE_API_URL`; it is not hard-coded
inside components.

**Authentication gap:** the frontend has no login page, token storage, or
`Authorization` header. Every function in `src/api/client.ts` calls `fetch`
without a bearer token, while most backend routes require authentication.

`TodoForm.tsx` and `TodoList.tsx` are leftovers from an earlier exercise and are
not used by `App.tsx`.

## 4. Authentication and authorization flow

### Authentication

- `ticket_api/auth.py` reads `JWT_SECRET_KEY` at import time and raises a
  `RuntimeError` unless it is set and at least 32 characters long.
- Passwords are hashed and verified with `pwdlib` (recommended hasher, Argon2).
- `create_access_token` issues an HS256 JWT valid for 15 minutes with `sub`
  (user id), `role`, `iat`, and `exp` claims.
- `OAuth2PasswordBearer(tokenUrl="token")` extracts the bearer token.
- `get_current_user` decodes the token, loads the user, and rejects missing or
  inactive users with HTTP 401.
- `POST /token` is defined in `ticket_api/main.py`. It validates credentials and
  returns `{access_token, token_type}`. Failed logins are rate-limited in memory:
  5 attempts per 15 minutes, then HTTP 429.

### Authorization

Authorization checks are currently implemented **inline in `ticket_api/main.py`**:

- Employees can access only their own profile and tickets.
- Agents can access all tickets.
- Only agents may set or clear `assignee_id`.
- Status changes are validated against `ALLOWED_TRANSITIONS`:
  `open → in_progress`, `in_progress → open/resolved`,
  `resolved → open/closed`, and `closed → no transitions`.
- Employee requests for another user's ticket are reported as 404 to avoid leaking existence.

`require_agent` exists in `ticket_api/auth.py` and returns HTTP 403 for non-agents,
but it is imported into `main.py` and is **not currently used through `Depends`**.

## 5. Database models and migration structure

### Models — `ticket_api/models.py`

- **`User`** (`users`): `id`, `name`, `email` (unique, indexed),
  `hashed_password`, `role` (default `employee`), `is_active` (default true).
- **`Ticket`** (`tickets`): `id`, `title`, `description`, `status` (default
  `open`), `priority` (default `medium`), `user_id` (FK to `users.id`),
  `assignee_id` (nullable FK to `users.id`), and a `comments` relationship.
- **`Comment`** (`comments`): `id`, `ticket_id` (FK to `tickets.id`),
  `user_id` (FK to `users.id`), `body`, and a `ticket` relationship.

There are no `created_at` or `due_at` columns yet.

### Migrations — active tree

Active migrations are under `ticket_api/alembic/` and are run with
`ticket_api/alembic.ini`:

1. `54157857e3ae` — create ticket tables (base revision).
2. `2da2ee71dfa7` — add authentication fields to users.
3. `f9a0bcd2132c` — add the missing `is_active` column (current head).

`ticket_api/alembic/env.py` uses `Base.metadata` as target metadata and honors a
`DATABASE_URL` environment override; otherwise it uses
`sqlite:///./ticket_api/ticket_api.db`.

The root `alembic/` directory is a **separate legacy migration tree** for earlier
tasks/users exercises. Do not use it for the current application.

## 6. API route locations

Every current API route is defined in `ticket_api/main.py`.

| Method | Path | Notes |
|---|---|---|
| GET | `/users/me` | Authenticated; returns the current user. |
| POST | `/users` | Public signup; always creates an `employee`. |
| POST | `/token` | Public login; returns a bearer token. |
| GET | `/users/{user_id}` | Authenticated; employees may view only themselves. |
| POST | `/tickets` | Authenticated; ticket owner is the current user. |
| GET | `/tickets` | Authenticated; employees are scoped to their own tickets, agents see all. Supports `status`, `priority`, `assignee_id`, `limit`, `offset`, `user_id`. |
| GET | `/tickets/{ticket_id}` | Authenticated; employees may view only their own tickets. |
| PATCH | `/tickets/{ticket_id}` | Authenticated; employees may update their own tickets but cannot assign; agents may assign. Status transitions are validated. |
| DELETE | `/tickets/{ticket_id}` | Authenticated; employees may delete their own tickets; agents may delete any. |
| POST | `/tickets/{ticket_id}/comments` | Authenticated; employees may comment only on their own tickets. |
| GET | `/tickets/{ticket_id}/comments` | Authenticated; employees may read comments only on their own tickets. |

## 7. SLA helper module

SLA policy helpers are in `ticket_api/sla.py`. The module is pure Python and has
no FastAPI, SQLAlchemy, or database imports.

| Name | Behavior |
|---|---|
| `SLA_HOURS` | High = 4 hours, medium = 24 hours, low = 72 hours. |
| `DUE_SOON_WINDOW` | 4 hours. |
| `ACTIVE_TICKET_STATUSES` | `open` and `in_progress`. |
| `utc_now()` | Returns a timezone-aware UTC datetime. |
| `to_aware_utc(value)` | Normalizes a datetime to aware UTC; naive values are treated as UTC. |
| `to_naive_utc(value)` | Produces naive UTC for SQLite storage and comparisons. |
| `calculate_due_at(created_at, priority)` | Returns `created_at + SLA_HOURS[priority]`. |
| `build_ticket_sla_fields(clock_value, priority)` | Returns the `(created_at, due_at)` pair for ticket creation. |
| `is_overdue(status, due_at, now)` | True only for active tickets with `due_at < now`. |
| `is_due_soon(status, due_at, now)` | True only for active tickets with `now <= due_at <= now + 4 hours`. |

The SLA helpers currently have unit tests in `ticket_api/tests/test_sla.py` but are
**not yet connected to application routes** or persistence.

## 8. Testing structure

- `ticket_api/tests/test_api.py` — API tests using `fastapi.testclient.TestClient`,
  an in-memory SQLite engine, and a `get_db` dependency override. Its `create_user`
  helper signs a user up, logs in, and sets the bearer header.
  - Current quirk: `create_user` is defined twice in the file; the second
    definition wins.
- `ticket_api/tests/test_sla.py` — pure unit tests for the SLA helpers. These do
  not require a database, authentication fixtures, `DATABASE_URL`,
  `JWT_SECRET_KEY`, or `SEED_PASSWORD`.
- `day09/test_items.py` — legacy exercise test, not part of the current app.
- Pytest is configured in `pyproject.toml` with `pythonpath = ["."]`.
- There is no `conftest.py`; fixtures live in `test_api.py`.
- The full backend suite requires `JWT_SECRET_KEY` (at least 32 characters)
  because `test_api.py` imports `ticket_api.main`, which imports `ticket_api.auth`.

## 9. Important commands

### Backend

Run from the repository root:

```powershell
$env:JWT_SECRET_KEY = "<at-least-32-character-secret>"
uv run uvicorn ticket_api.main:app --reload
```

The server defaults to `http://localhost:8000`. `DATABASE_URL` may be overridden;
the default is `sqlite:///./ticket_api/ticket_api.db`.

Full backend tests:

```powershell
$env:JWT_SECRET_KEY = "<at-least-32-character-secret>"
uv run pytest -q
```

Focused SLA tests (no authentication environment required):

```powershell
uv run pytest -q ticket_api/tests/test_sla.py
```

Focused API tests:

```powershell
$env:JWT_SECRET_KEY = "<at-least-32-character-secret>"
uv run pytest -q ticket_api/tests/test_api.py
```

Migrations (documented only; do not run during routine tasks):

```powershell
uv run alembic -c ticket_api/alembic.ini upgrade head
```

### Frontend

Run from `Day11/ticket-ui/`:

```powershell
npm run dev
npm run build
npm run lint
```

- `npm run dev` starts Vite on `http://localhost:5173`.
- `npm run build` runs `tsc -b && vite build`.
- `npm run lint` runs `oxlint`.
- Do not run `npm install` without approval.
- Set `VITE_API_URL` in `Day11/ticket-ui/.env`.

## 10. Legacy folders

These are separate or older learning code and must not be confused with the
current application:

- `day09/` — earlier FastAPI exercise with bare sibling imports.
- `app/` — partial package (`models.py`, `repository.py`, `service.py`,
  `errors.py`) with no FastAPI application.
- Root `alembic/` and root `alembic.ini` — older migration tree.
- Root `main.py` — prints `Hello, Full Stack!`; it is not the app.
- `day10/` — earlier database/tasks exercise.
- Root `package.json` — not the frontend package; the real one is
  `Day11/ticket-ui/package.json`.
- `tasks.db`, `tasks_backup.db` — older exercise databases.
