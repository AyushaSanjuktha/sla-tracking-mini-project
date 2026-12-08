# Employee Support Ticket Management System Constitution

**Version:** 1.0.0  
**Ratified:** 2026-12-08  
**Last amended:** 2026-12-08

## Purpose

This constitution defines the non-negotiable engineering principles for the Employee Support Ticket Management System. All specifications, plans, tasks, and implementation changes must comply with these principles.

## Core Principles

### I. Clean, Readable Python Code

Python code MUST be clear, readable, and consistent with the conventions already used in the repository. Names MUST communicate intent, control flow MUST be easy to follow, and unnecessary complexity MUST be avoided. Code is read more often than it is written, so readability takes priority over cleverness.

### II. Type Hints for Python Functions

Every Python function MUST have complete type hints for its parameters and return value. Public functions and dependency-injected functions MUST use precise types. Type hints MUST describe actual behavior and MUST NOT be used as misleading documentation.

### III. Small Functions with Single Responsibilities

Functions MUST be small and MUST have one clear responsibility. A function that validates input, performs persistence, and builds a response MUST be split into smaller units. Each module SHOULD have one primary job, and business rules SHOULD live in focused, testable functions rather than being buried inside route handlers.

### IV. FastAPI and Pydantic Conventions

FastAPI and Pydantic code MUST follow the framework conventions already established in the project:

- Request and response bodies MUST use explicit Pydantic models.
- Input validation MUST use Pydantic fields, validators, and enums where appropriate.
- Route handlers MUST use dependency injection for database sessions and authentication.
- HTTP errors MUST use the project's existing error-response conventions.
- ORM models MUST NOT be exposed directly as API contracts.
- Route handlers MUST remain thin and delegate reusable business rules to focused functions.

### V. React and TypeScript Conventions

Frontend code MUST use React with TypeScript and follow the project's existing structure:

- Page-level components MUST live in `src/pages/`.
- Reusable components MUST live in `src/components/`.
- API requests MUST remain centralized in `src/api/client.ts`.
- UI components MUST NOT call `fetch` directly.
- Routes MUST remain defined in `src/App.tsx`.
- API data and component props MUST have explicit TypeScript types.
- `any` MUST NOT be used to bypass type safety.
- Components MUST display loading, empty, and error states where data is loaded.
- Form inputs MUST have accessible labels.

### VI. Authentication and Authorization on Protected APIs

Protected API endpoints MUST require authentication. Authorization MUST be enforced on the server for every protected operation, including role checks, ownership checks, and scope restrictions. Client-side checks MUST NOT be treated as security controls. Access MUST be denied by default unless an endpoint is intentionally public.

### VII. No Hardcoded Secrets

Secrets MUST NOT be hardcoded in source code, tests, configuration files, or committed documents. Credentials, signing keys, and passwords MUST come from environment variables or an approved secret-management mechanism. Example values MUST be clearly non-production placeholders.

### VIII. Parameterized Database Operations Through SQLAlchemy

Database access MUST use SQLAlchemy's parameterized query mechanisms. Raw string interpolation of user input into SQL MUST NOT be used. Transactions MUST be explicit, sessions MUST be closed reliably, and schema changes MUST be delivered through migrations.

### IX. Unit and API Tests for Backend Changes

Every backend behavior change MUST include appropriate automated tests. Business rules MUST have focused unit tests. API contracts, validation, authentication, authorization, and error handling MUST have API tests. Existing tests MUST continue to pass after a change, and test results MUST be reported accurately.

### X. Review AI-Generated Code Before Accepting It

AI-generated code MUST be reviewed before it is accepted. Reviewers MUST verify correctness, security, test coverage, adherence to this constitution, and consistency with the existing codebase. Generated code MUST NOT be merged solely because it compiles or because tests happen to pass.

### XI. No New Dependencies Without Approval

No new runtime or development dependency may be added without explicit approval. This includes Python packages, JavaScript packages, testing frameworks, database tools, and infrastructure libraries. Existing dependencies and standard-library features MUST be preferred.

## Compliance and Enforcement

- Every change MUST comply with this constitution.
- Reviewers MUST check compliance before accepting a change.
- Any unavoidable deviation MUST be documented and explicitly approved.
- Complexity MUST be justified by a concrete requirement.
- Security, correctness, and testability MUST NOT be traded away for speed.

## Development Workflow

1. A feature begins with an approved specification.
2. A technical plan and task breakdown follow the specification.
3. Implementation changes only the files approved in the plan.
4. Backend changes include unit and API tests.
5. The full test suite is run and the result is reported.
6. AI-generated code is reviewed before acceptance.
7. New dependencies require approval before they are introduced.

## Governance

This constitution supersedes conflicting local practices. Amendments require explicit approval, a documented rationale, and an incremented version number. All specifications, plans, and task lists MUST be checked against this document.
