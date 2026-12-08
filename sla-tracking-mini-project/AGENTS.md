# AGENTS.md

## Project overview
Employee Support Ticket Management System: FastAPI + SQLAlchemy backend with JWT
auth, plus a React + TypeScript + Vite frontend. Detailed map:
`docs/architecture.md`.

## Locations
- Backend: `ticket_api/` — app/routes `main.py`, models `models.py`, schemas
  `schemas.py`, auth/JWT `auth.py`, DB `db.py`, errors `errors.py`, SLA helpers
  `sla.py`, migrations `ticket_api/alembic/`, tests `ticket_api/tests/`.
- Frontend: `Day11/ticket-ui/` — routes `src/App.tsx`, pages `src/pages/`,
  components `src/components/`, API client `src/api/client.ts`.

## Commands
Backend commands run from the repository root.

Backend server (requires `JWT_SECRET_KEY`, at least 32 characters):
```powershell
$env:JWT_SECRET_KEY = "<at-least-32-character-secret>"
uv run uvicorn ticket_api.main:app --reload
```

Backend tests (full suite requires `JWT_SECRET_KEY`):
```powershell
$env:JWT_SECRET_KEY = "<at-least-32-character-secret>"
uv run pytest -q
```
Focused SLA unit tests do not require `JWT_SECRET_KEY`:
```powershell
uv run pytest -q ticket_api/tests/test_sla.py
```

Frontend commands (from `Day11/ticket-ui/`):
```powershell
npm run dev
npm run build
npm run lint
```
Set `VITE_API_URL` in `Day11/ticket-ui/.env` (default `http://localhost:8000`).

## Conventions
- Follow the approved spec, plan, and tasks; change only necessary files.
- Preserve existing functionality and unrelated changes.
- Do not install dependencies without approval.
- Use type hints and small, readable functions.
- Reuse `ticket_api/sla.py` instead of duplicating SLA logic.
- Keep frontend API calls in `src/api/client.ts`; avoid `any` and hard-coded URLs.
- Review changes and report test results.

## Legacy code
`day09/`, `app/`, root `alembic/`, root `main.py`, and `day10/` are older
learning code; do not treat them as the current application.
