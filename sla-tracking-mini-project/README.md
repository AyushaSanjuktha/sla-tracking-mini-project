# SLA Tracking Mini-Project

An end-to-end Ticket Management System with **Service Level Agreement (SLA) tracking**. The application assigns deadlines to tickets based on priority, identifies overdue tickets, and provides an SLA dashboard to monitor ticket status.

## Project Overview

This project implements priority-based SLA tracking in a ticket management application. Each ticket receives a due date based on its priority. Users can view ticket deadlines, identify overdue tickets, filter tickets, and monitor SLA performance through a dashboard.

## Features

- **JWT Authentication:** Secure login using JSON Web Tokens.
- **Priority-Based SLA:** Automatic deadline calculation based on ticket priority.
- **Automatic Recalculation:** Updates the due date when ticket priority changes.
- **Overdue Detection:** Identifies tickets that have crossed their SLA deadline.
- **Overdue Filtering:** Filter tickets based on their overdue status.
- **SLA Dashboard:** Displays open tickets, overdue tickets, due-soon tickets, and priority-wise counts.
- **Role-Based Access:** Employees view their own tickets, while agents can view all tickets.
- **Ticket Management:** Create, view, and manage tickets.
- **Automated Testing:** Backend unit/API tests and Playwright end-to-end testing.

## SLA Rules

| Priority | SLA Target |
|---|---:|
| High | 4 hours |
| Medium | 24 hours |
| Low | 72 hours |

SLA calculations use UTC calendar hours. Weekends and holidays are included.

The due date is calculated from the original ticket creation time. If priority changes, the due date is recalculated using the original creation time.

A ticket is considered overdue when:
- Its status is Open or In Progress.
- The current time is later than its SLA due date.

Resolved and closed tickets are not considered overdue.

## Tech Stack

### Backend
- Python
- FastAPI
- SQLAlchemy
- Alembic
- Pydantic
- SQLite
- JWT Authentication
- Pytest

### Frontend
- React
- TypeScript
- Vite
- CSS

### Testing
- Pytest
- Playwright

## Project Structure

```text
sla-tracking-mini-project/
├── backend/
│   ├── ticket_api/
│   │   ├── alembic/
│   │   ├── tests/
│   │   ├── auth.py
│   │   ├── db.py
│   │   ├── errors.py
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── seed.py
│   │   └── sla.py
│   ├── alembic.ini
│   └── pyproject.toml
│
├── frontend/
│   ├── e2e/
│   ├── src/
│   ├── package.json
│   └── playwright.config.ts
│
├── specs/
│   └── 001-sla-tracking/
│       ├── spec.md
│       ├── plan.md
│       └── tasks.md
│
├── docs/
│   └── architecture.md
│
├── AI_USAGE.md
├── README.md
└── .gitignore
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone <your-github-repository-url>
cd sla-tracking-mini-project
```

### 2. Backend setup

From the project root, enter the backend directory:

```bash
cd backend
```

Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\activate
```

Install dependencies using the project's dependency file:

```bash
pip install -e .
```

Set the JWT secret key:

```powershell
$env:JWT_SECRET_KEY = "replace-with-a-secret-of-at-least-32-characters"
```

Apply database migrations:

```bash
alembic upgrade head
```

Start the backend:

```bash
uvicorn ticket_api.main:app --reload
```

Backend API:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### 3. Frontend setup

From the project root, open another terminal and enter the frontend directory:

```bash
cd frontend
npm install
```

Create a `.env` file from the example if required:

```powershell
copy .env.example .env
```

The example uses:

```env
VITE_API_URL=http://localhost:8000
```

Start the frontend:

```bash
npm run dev
```

Frontend:

```text
http://localhost:5173
```

## Testing

### Backend tests

From the `backend/` directory:

```bash
pytest -q
```

### Frontend build

From the `frontend/` directory:

```bash
npm run build
```

### Frontend lint

From the `frontend/` directory:

```bash
npm run lint
```

### Playwright E2E test

From the `frontend/` directory, with the backend and frontend servers running:

```bash
npx playwright test e2e/sla.spec.ts
```

## Verification Results

The implementation was verified with:

| Verification | Result |
|---|---|
| Backend tests | 59 passed |
| Frontend build | Passed |
| Frontend lint | Passed with 2 pre-existing warnings |
| Playwright E2E | 1 passed |
| Migration upgrade/downgrade | Passed on copied SQLite database |

The backend count covers the 31 API tests and 28 SLA unit tests included in this repository. The real project database was not modified during migration verification.

## API Endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| `/token` | POST | User login |
| `/tickets` | GET | List tickets |
| `/tickets` | POST | Create ticket |
| `/tickets/{ticket_id}` | GET | View ticket details |
| `/tickets/{ticket_id}` | PATCH | Update ticket |
| `/dashboard/sla` | GET | Retrieve SLA dashboard metrics |

The ticket list endpoint supports overdue filtering:

```text
GET /tickets?overdue=true
GET /tickets?overdue=false
```

## Specification and Planning

The project follows a specification-driven development approach.

- `specs/001-sla-tracking/spec.md` – Feature requirements.
- `specs/001-sla-tracking/plan.md` – Technical implementation plan.
- `specs/001-sla-tracking/tasks.md` – Development task breakdown.

## Future Enhancements

- Email notifications for upcoming SLA deadlines.
- SLA performance reports.
- Configurable SLA policies.
- Advanced dashboard analytics.
- Business-hour-based SLA calculations.

## Author

**Ayusha Sanjuktha**  
B.Tech – Computer Science and Engineering

---

This project was developed as part of a Full Stack Development internship learning track.
