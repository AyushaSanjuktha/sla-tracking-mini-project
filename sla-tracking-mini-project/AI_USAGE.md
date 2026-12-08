# AI Usage Disclosure

## AI Tool Used

**OpenCode AI**

## Purpose of AI Assistance

AI assistance was used during the development of the SLA Tracking Mini-Project to improve development efficiency and support implementation.

The assistance covered:

- Understanding project requirements and converting them into a feature specification.
- Preparing the technical implementation plan and task breakdown.
- Implementing backend SLA calculation logic and API changes.
- Creating and reviewing database migration scripts.
- Implementing frontend authentication and SLA-related UI components.
- Developing the SLA dashboard and overdue ticket filtering.
- Writing and improving backend tests and Playwright end-to-end tests.
- Reviewing code structure and resolving implementation issues.

## Human Verification

AI-generated changes were reviewed and verified through project testing.

The following verification steps were performed:

| Verification | Result |
|---|---|
| Backend test suite | 59 passed |
| Frontend production build | Passed |
| Frontend lint | Passed with 2 pre-existing warnings |
| Playwright E2E test | 1 passed |
| Database migration upgrade | Passed |
| Database migration downgrade | Passed |
| Migration re-upgrade | Passed |

Database migration testing was performed using a copied SQLite database. The original project database remained unchanged.

## Responsibility

AI was used as a development assistant, not as a replacement for understanding or verification.

The implementation was checked against the approved specification, and test results were reviewed to verify the expected functionality.

Final code review and deployment decisions remain the responsibility of the project author.

## Disclosure

This project was developed with AI assistance using OpenCode. AI-assisted implementation was validated through automated tests, frontend build and lint checks, and isolated database migration testing.
