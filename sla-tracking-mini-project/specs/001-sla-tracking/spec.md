# Feature Specification: SLA Tracking

**Feature Branch:** `001-sla-tracking`  
**Created:** 2026-12-08  
**Status:** Approved
**Input:** Day 13 — Spec-Driven Delivery and Mini-Project 1: add SLA tracking to the existing Employee Support Ticket Management System.

## Overview

The system must track a single SLA due date for each ticket based on the ticket's priority and original creation time. It must expose overdue filtering on the existing ticket list endpoint and provide dashboard counts for open, overdue, and due-soon tickets through `GET /dashboard/sla`, including open tickets grouped by priority.

Ticket API responses must include the calculated `due_at` field. The ticket list and ticket detail page must display the SLA due date, and overdue tickets must display a visible badge containing the text "Overdue".

The SLA uses calendar time. Weekends count. Business hours and holidays are out of scope.

## Clarifications

### Session 2026-12-08

- Open ticket counts and open tickets grouped by priority use tickets with status `open` only.
- Due-soon tickets include only tickets with status `open` or `in_progress`.
- A ticket is due soon when its due date is between the current time and exactly 4 hours from now, inclusive.
- A ticket due exactly now is not overdue, but it is due soon.
- The dashboard is exposed through `GET /dashboard/sla`.
- The `overdue` filter combines with the existing `status`, `priority`, `assignee_id`, `limit`, and `offset` filters using AND semantics.
- The filtered total is calculated after all filters are applied and before pagination.
- Existing tickets with missing `created_at` values are backfilled using the migration timestamp, and their due dates are calculated from that backfilled creation time.
- Backfilled historical creation times are approximate and must be documented as such.

## User Scenarios & Testing

### User Story 1 — Find overdue tickets (Priority: P1)

As an employee or agent, I need to identify tickets that have passed their SLA due date so that urgent work can be prioritized.

**Why this priority:** Overdue visibility is the core outcome of SLA tracking and must work before dashboard reporting is useful.

**Independent Test:** Create tickets at known priorities and creation times, advance the current UTC time past the calculated due date, and verify that `GET /tickets?overdue=true` returns exactly the overdue tickets while `GET /tickets?overdue=false` returns the rest. Repeat with existing filters and pagination to verify AND semantics and the filtered total.

**Acceptance Scenarios:**

1. **Given** an open high-priority ticket created at a known UTC time, **When** the current UTC time is later than creation time plus 4 hours, **Then** `GET /tickets?overdue=true` includes the ticket.
2. **Given** an in-progress medium-priority ticket created at a known UTC time, **When** the current UTC time is later than creation time plus 24 hours, **Then** `GET /tickets?overdue=true` includes the ticket.
3. **Given** a low-priority ticket created at a known UTC time, **When** the current UTC time is later than creation time plus 72 hours, **Then** `GET /tickets?overdue=true` includes the ticket.
4. **Given** a ticket whose due date is exactly the current UTC time, **When** `GET /tickets?overdue=true` is called, **Then** the ticket is not included.
5. **Given** a resolved or closed ticket whose due date has passed, **When** `GET /tickets?overdue=true` is called, **Then** the ticket is not included.
6. **Given** a resolved or closed ticket whose due date has passed, **When** `GET /tickets?overdue=false` is called, **Then** the ticket is included because it is not overdue.
7. **Given** a ticket whose due date has not passed and whose status is open or in progress, **When** `GET /tickets?overdue=false` is called, **Then** the ticket is included.
8. **Given** a ticket whose due date has passed and whose status is open or in progress, **When** `GET /tickets?overdue=false` is called, **Then** the ticket is excluded.
9. **Given** a request with `overdue=true` and one or more of `status`, `priority`, or `assignee_id`, **When** `GET /tickets` is called, **Then** every returned ticket satisfies all supplied filters using AND semantics.
10. **Given** a request with `overdue`, other filters, `limit`, and `offset`, **When** `GET /tickets` is called, **Then** `total` equals the count after all filters are applied and before pagination.

### User Story 2 — View SLA dashboard counts (Priority: P1)

As an employee or agent, I need a dashboard that summarizes open, overdue, and due-soon tickets so that I can understand the current SLA workload.

**Why this priority:** The dashboard is the primary reporting surface for SLA tracking.

**Independent Test:** Seed tickets with different statuses, priorities, and due dates, call `GET /dashboard/sla` as an employee and as an agent, and verify the counts and priority grouping against the seeded data.

**Acceptance Scenarios:**

1. **Given** an employee with tickets, **When** the employee calls `GET /dashboard/sla`, **Then** the open, overdue, and due-soon counts and the open-by-priority grouping include only that employee's tickets.
2. **Given** an agent and tickets owned by multiple employees, **When** the agent calls `GET /dashboard/sla`, **Then** the counts and grouping include all tickets.
3. **Given** tickets with different priorities and statuses, **When** `GET /dashboard/sla` is called, **Then** the response contains `open_count`, `overdue_count`, `due_soon_count`, and `open_by_priority` with `low`, `medium`, and `high` counts.
4. **Given** tickets with status `open`, `in_progress`, `resolved`, and `closed`, **When** `GET /dashboard/sla` is called, **Then** only tickets with status `open` contribute to `open_count` and `open_by_priority`.
5. **Given** an open or in-progress ticket whose due date is exactly the current UTC time, **When** `GET /dashboard/sla` is called, **Then** the ticket contributes to `due_soon_count` and not to `overdue_count`.
6. **Given** an open or in-progress ticket whose due date is exactly 4 hours from the current UTC time, **When** `GET /dashboard/sla` is called, **Then** the ticket contributes to `due_soon_count`.
7. **Given** an open or in-progress ticket whose due date is later than 4 hours from the current UTC time, **When** `GET /dashboard/sla` is called, **Then** the ticket does not contribute to `due_soon_count`.
8. **Given** a resolved or closed ticket whose due date is within the next 4 hours, **When** `GET /dashboard/sla` is called, **Then** the ticket does not contribute to `due_soon_count`.
9. **Given** the dashboard data is loading, **When** the dashboard is displayed, **Then** a loading state is shown.
10. **Given** there are no tickets or no matching dashboard data, **When** the dashboard is displayed, **Then** an empty state is shown.
11. **Given** the dashboard data cannot be loaded, **When** the dashboard is displayed, **Then** an error state is shown.

### User Story 3 — Recalculate the due date after a priority change (Priority: P2)

As a user, I need a ticket's SLA due date to follow its current priority while remaining anchored to the original creation time.

**Why this priority:** Priority changes are a normal part of ticket handling, and the SLA must remain accurate without resetting the clock.

**Independent Test:** Change a ticket's priority after creation and verify that the new due date is calculated from the original creation time and the new priority's target.

**Acceptance Scenarios:**

1. **Given** a ticket created at a known UTC time with low priority, **When** its priority is changed to high, **Then** the due date becomes the original creation time plus 4 hours.
2. **Given** a ticket created at a known UTC time with high priority, **When** its priority is changed to medium, **Then** the due date becomes the original creation time plus 24 hours.
3. **Given** a ticket whose original creation time is in the past, **When** its priority changes, **Then** the due date is calculated from the original creation time, not from the time of the priority change.

### User Story 4 — See SLA deadlines in the UI (Priority: P2)

As an employee or agent, I need to see the SLA due date on ticket lists and ticket details, and I need overdue tickets to be clearly labelled, so that I can identify deadlines without relying on colour alone.

**Why this priority:** The SLA is only useful if users can see the due date and recognise overdue tickets in the interface.

**Independent Test:** Open the ticket list and a ticket detail page for tickets with known due dates, including an overdue ticket, and verify that the due date is displayed and that the overdue ticket shows a visible badge containing the text "Overdue".

**Acceptance Scenarios:**

1. **Given** a ticket with a calculated SLA due date, **When** the ticket list is displayed, **Then** the ticket list displays the SLA due date.
2. **Given** a ticket with a calculated SLA due date, **When** the ticket detail page is displayed, **Then** the ticket detail page displays the SLA due date.
3. **Given** an overdue ticket, **When** it is displayed in the UI, **Then** it shows a visible badge containing the exact text "Overdue".
4. **Given** an overdue ticket, **When** it is displayed in the UI, **Then** overdue status is not communicated solely through colour.

### Edge Cases

- A ticket due exactly at the current UTC time is not overdue.
- A ticket due exactly at the current UTC time is due soon when its status is `open` or `in_progress`.
- A ticket due exactly 4 hours from the current UTC time is due soon.
- Resolved and closed tickets are never overdue, even after their due dates have passed.
- Resolved and closed tickets are never due soon, even when their due dates are within the next 4 hours.
- A priority change recalculates the due date from the original creation time and can immediately make a ticket overdue.
- Weekends count toward elapsed SLA time.
- A due-soon ticket is not already overdue.
- Existing tickets without a recorded creation time receive the migration timestamp as an approximate creation time, and their due dates are calculated from that value.

## Requirements

### Functional Requirements

- **FR-001:** High-priority tickets MUST have an SLA due date of 4 hours after the original ticket creation time.
- **FR-002:** Medium-priority tickets MUST have an SLA due date of 24 hours after the original ticket creation time.
- **FR-003:** Low-priority tickets MUST have an SLA due date of 72 hours after the original ticket creation time.
- **FR-004:** The SLA due date MUST be calculated from the original ticket creation time.
- **FR-005:** When a ticket's priority changes, the SLA due date MUST be recalculated using the original ticket creation time and the new priority.
- **FR-006:** A ticket MUST be considered overdue when its status is `open` or `in_progress` and the current UTC time is later than its SLA due date.
- **FR-007:** Resolved and closed tickets MUST NOT be considered overdue.
- **FR-008:** `GET /tickets?overdue=true` MUST return overdue tickets.
- **FR-009:** `GET /tickets?overdue=false` MUST return non-overdue tickets.
- **FR-010:** The `overdue` filter MUST combine with the existing `status`, `priority`, `assignee_id`, `limit`, and `offset` filters using AND semantics.
- **FR-011:** The filtered ticket total MUST be calculated after all filters are applied and before pagination.
- **FR-012:** The dashboard MUST be available at `GET /dashboard/sla`.
- **FR-013:** The dashboard response MUST contain `open_count`, `overdue_count`, `due_soon_count`, and `open_by_priority`.
- **FR-014:** `open_count` MUST count only tickets with status `open`.
- **FR-015:** `open_by_priority` MUST contain the counts of tickets with status `open` grouped under `low`, `medium`, and `high`.
- **FR-016:** `open_by_priority` MUST include all three priority keys, including when a count is zero.
- **FR-017:** `overdue_count` MUST count tickets that satisfy the overdue definition.
- **FR-018:** `due_soon_count` MUST count only tickets with status `open` or `in_progress`.
- **FR-019:** A ticket MUST be considered due soon when its due date is between the current time and exactly 4 hours from the current time, inclusive, and it is not already overdue.
- **FR-020:** A ticket due exactly now MUST NOT be considered overdue, but MUST be considered due soon when its status is `open` or `in_progress`.
- **FR-021:** Resolved and closed tickets MUST NOT be considered due soon.
- **FR-022:** Employees MUST see dashboard counts for their own tickets.
- **FR-023:** Agents MUST see dashboard counts for all tickets.
- **FR-024:** Dashboard counts are independent; a ticket may contribute to more than one count when its status and due date satisfy multiple definitions.
- **FR-025:** SLA calculations MUST use calendar time; weekends MUST count.
- **FR-026:** Business hours and holidays MUST NOT affect SLA calculations.
- **FR-027:** All timestamps MUST use UTC.
- **FR-028:** A ticket whose due date is exactly the current UTC time MUST NOT be considered overdue.
- **FR-029:** The dashboard MUST support loading, empty, and error states.
- **FR-030:** The system MUST NOT implement separate response-time or resolution-time SLAs.
- **FR-031:** Ticket API responses MUST include the calculated `due_at` field for each returned ticket.
- **FR-032:** The ticket list UI MUST display the SLA due date.
- **FR-033:** The ticket detail UI MUST display the SLA due date.
- **FR-034:** Overdue tickets in the UI MUST display a visible badge containing the exact text "Overdue".
- **FR-035:** Overdue status MUST NOT be communicated solely through a colour change.
- **FR-036:** Existing tickets with missing `created_at` values MUST be backfilled using the timestamp when the migration is applied.
- **FR-037:** The SLA due date for backfilled tickets MUST be calculated from the backfilled `created_at` value.
- **FR-038:** Documentation MUST state that backfilled historical creation times are approximate.

### Dashboard Response Structure

`GET /dashboard/sla` MUST return a JSON object with this structure:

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

- `open_count` is a non-negative integer counting tickets with status `open`.
- `overdue_count` is a non-negative integer counting overdue tickets.
- `due_soon_count` is a non-negative integer counting due-soon tickets.
- `open_by_priority` contains non-negative integer counts for `low`, `medium`, and `high`.
- All counts are scoped to the requesting user: employees see their own tickets, and agents see all tickets.
- The response does not require a list of tickets; it contains counts and priority grouping only.

### Key Entities

- **Ticket:** The existing support ticket. SLA behavior depends on its priority, status, `created_at`, and calculated `due_at`. The original creation time MUST remain the anchor for due-date calculations after priority changes.
- **SLA Due Date (`due_at`):** The deadline derived from the ticket's original creation time and current priority: 4 hours for high, 24 hours for medium, or 72 hours for low.
- **Overdue State:** A derived state that is true only for tickets in `open` or `in_progress` status whose due date is earlier than the current UTC time.
- **Due-Soon State:** A derived state for tickets in `open` or `in_progress` status whose due date is between the current time and exactly 4 hours from now, inclusive, and which are not already overdue.
- **Dashboard Summary:** The role-scoped response from `GET /dashboard/sla` containing `open_count`, `overdue_count`, `due_soon_count`, and `open_by_priority`.

## Success Criteria

### Measurable Outcomes

- **SC-001:** For every priority, the calculated due date equals the original creation time plus the required target: 4 hours for high, 24 hours for medium, and 72 hours for low.
- **SC-002:** Changing a ticket's priority recalculates the due date from the original creation time, including when the ticket is already old enough to be immediately overdue.
- **SC-003:** `GET /tickets?overdue=true` returns every overdue ticket and no non-overdue ticket.
- **SC-004:** `GET /tickets?overdue=false` returns every non-overdue ticket and no overdue ticket.
- **SC-005:** A ticket due exactly at the current UTC time is treated as not overdue.
- **SC-006:** Resolved and closed tickets never appear in the overdue result set, regardless of their due dates.
- **SC-007:** `GET /dashboard/sla` returns the required response structure with role-scoped counts.
- **SC-008:** `open_count` and `open_by_priority` include only tickets with status `open`.
- **SC-009:** `due_soon_count` includes only `open` and `in_progress` tickets whose due date is between the current time and exactly 4 hours from now, inclusive, and which are not overdue.
- **SC-010:** A ticket due exactly now contributes to `due_soon_count` and not to `overdue_count`.
- **SC-011:** Dashboard counts and priority grouping match the tickets visible to the requesting employee or agent.
- **SC-012:** The dashboard demonstrably renders loading, empty, and error states.
- **SC-013:** `overdue` combines with `status`, `priority`, `assignee_id`, `limit`, and `offset` using AND semantics, and `total` reflects all filters before pagination.
- **SC-014:** Every ticket returned by the API includes a calculated `due_at` field.
- **SC-015:** The ticket list and ticket detail page display the SLA due date.
- **SC-016:** Overdue tickets display a visible badge containing the exact text "Overdue" and are not identified by colour alone.
- **SC-017:** Existing tickets without `created_at` receive the migration timestamp, their due dates are calculated from it, and the approximate nature of those historical timestamps is documented.

## Out of Scope

- Separate response-time SLAs.
- Separate resolution-time SLAs.
- Business-hours calculations.
- Holiday calendars.
- Any SLA target other than the three priority-based targets defined above.
