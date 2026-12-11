# Day 16 – FS08: Cross-Functional Pairing Lab
## QA Testing Report

### 1. Project Information

| Item | Details |
|---|---|
| Module | FS08 – Automated Testing & AI-Assisted Refactoring |
| Day | 16 |
| Project | Support Ticket Management System |
| Frontend | React, TypeScript, Vite |
| Backend | FastAPI, Python |
| Testing Tool | Playwright |
| Browser | Chromium |
| QA Activity | Exploratory Testing and E2E Testing |

### 2. Objective

The objective of this activity is to evaluate the support ticket management application from a QA perspective.

The testing focuses on ticket creation, authentication, authorization, ticket status updates and AI-assisted ticket suggestions.

### 3. Exploratory Test Charters

#### QA-01: Ticket Creation
**Objective:** Verify ticket creation with valid and invalid inputs.

Test activities:
- Create a ticket with valid information.
- Try submitting an empty title.
- Try submitting an empty description.
- Check validation messages.

Expected result: Valid tickets should be created successfully, and invalid inputs should be rejected with appropriate validation messages.

#### QA-02: Authentication
**Objective:** Verify login and protected-page access.

Test activities:
- Open a protected page without logging in.
- Try logging in with invalid credentials.
- Log in using valid credentials.

Expected result: Unauthorized users should not access protected pages. Invalid credentials should be rejected.

#### QA-03: Ticket Status Management
**Objective:** Verify ticket status updates.

Test activities:
- Create a new ticket.
- Change its status to in_progress.
- Change its status to resolved.
- Change its status to closed.

Expected result: Valid status transitions should be saved and displayed correctly.

#### QA-04: Ticket Authorization
**Objective:** Verify employee-level ticket access restrictions.

Test activities:
- Log in as one employee.
- Try accessing another employee's ticket.
- Try modifying a ticket that does not belong to the logged-in employee.

Expected result: Unauthorized access and modifications should be prevented.

#### QA-05: AI Ticket Suggestions
**Objective:** Verify the behavior of AI-based ticket suggestions.

Test activities:
- Submit a ticket with valid information.
- Submit a ticket with blank fields.
- Check whether email addresses and phone numbers are masked before sending data to the AI provider.
- Simulate an unavailable AI service.

Expected result: Inputs should be validated, sensitive information should be masked, and AI failures should be handled safely.

### 4. Playwright E2E Test Scenarios

| Test ID | Scenario | Expected Result |
|---|---|---|
| PW-01 | Employee creates, updates and closes a ticket. | Ticket lifecycle completes successfully. |
| PW-02 | Unauthenticated user attempts to access a protected page and log in with invalid credentials. | Protected access is denied and invalid login is rejected. |
| PW-03 | Employee attempts to create a ticket with invalid or empty inputs. | Validation prevents invalid ticket creation. |

**Existing implementation:** PW-01 is implemented in `e2e/ticket-lifecycle.spec.ts` and previously passed three consecutive executions.

PW-02 and PW-03 are proposed additional tests and should be implemented and executed before marking all three scenarios complete.

### 5. Defect Reporting Format

All defects identified during testing should follow this format:

| Field | Description |
|---|---|
| Defect ID | Unique defect number |
| Title | Short description of the issue |
| Module | Affected application module |
| Test Case ID | Related test scenario |
| Severity | Critical / High / Medium / Low |
| Preconditions | Required initial conditions |
| Steps to Reproduce | Steps to reproduce the issue |
| Expected Result | Expected application behavior |
| Actual Result | Observed application behavior |
| Evidence | Screenshot, log or test report |
| Status | Open / In Progress / Fixed / Verified |

No unverified defects are reported in this document.

### 6. Learning Note – Five Lines

1. I learned how exploratory testing helps identify issues beyond predefined test cases.
2. I understood how QA engineers approach an application from the user's perspective.
3. I learned the importance of testing authentication, authorization, input validation and error handling.
4. I understood how Playwright automates user workflows and verifies application behavior.
5. One concrete handoff improvement is to include clear reproduction steps, expected results, actual results and screenshots in every defect report.

### 7. Contribution and Handoff

- QA report and exploratory test charters: Prepared by the developer.
- Playwright scenarios: Identified and documented by the developer.
- QA review and repository commit: To be completed by the QA partner.
- Defect verification: To be completed based on actual test execution.

### 8. Conclusion

This activity provides a QA-oriented review of the support ticket management application. It defines five exploratory testing charters, three Playwright E2E scenarios and a standard defect-reporting format.

The report establishes a structured testing and handoff process between development and QA.