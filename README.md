# Leavebook

A leave-management app for employees and their managers. An employee requests time off, their manager
approves or rejects it, and the employee can come back later and understand what was decided and why.

> Status: planning. No application code exists at this commit.

## 1. Initial plan (written before coding)

### Problem

Requests live in informal messages. Employees lose track of what they asked for and what was decided.
Managers have no queue, no context and no consistent way to communicate an outcome.

### Journey

1. The employee signs in and sees their remaining annual leave and their requests.
2. They choose a leave type and dates. Before sending, they see how many working days it uses and
   whether anything blocks it.
3. They send it. It is saved as **pending** and the days are reserved.
4. Their manager signs in and sees a queue of pending requests, oldest first.
5. The manager opens one and sees the dates, the reason, the employee's balance and who else in the
   team is away.
6. The manager approves, or rejects with a reason.
7. The employee returns, sees the outcome, who decided, when, and any note.

Unhappy paths: invalid dates, not enough balance, overlapping dates, changed plans, a request that was
already decided in another tab, an expired session, someone opening a link that is not theirs.

### Open questions and the answers I will proceed with

| # | Question | Working answer |
|---|---|---|
| Q1 | Who may approve? | Only the employee's own line manager. |
| Q2 | Calendar days or working days? | Working days, Monday to Friday. |
| Q3 | Do pending requests use up balance? | Yes, they reserve it, so nobody can over-request. |
| Q4 | Does sick leave use annual leave? | No. Only annual leave has an allowance. |
| Q5 | Can leave be in the past? | Sick leave yes (people report it afterwards). Other types no. |
| Q6 | Must a manager explain? | For a rejection yes, for an approval it is optional. |
| Q7 | Can an employee change their mind? | They can cancel while pending, or after approval until the leave starts. |
| Q8 | Can a request be edited? | No. Cancel and send a new one, so the manager never approves something that changed underneath them. |
| Q9 | What about a manager's own leave? | Out of scope. Manager accounts review only. |

### Assumptions

- One country, one time zone, everyone works Monday to Friday, full days only.
- Every employee has exactly one manager. Accounts are created by someone else (here: sample data).
- 20 days of annual leave per calendar year, no carry-over.

### Priorities

1. The complete cross-role workflow, saved correctly.
2. Rules enforced in the backend, including who can see what.
3. A clear interface, including error and empty states.
4. Reproducible Docker setup.
5. Extras only if they serve the core outcome.

### Risks

| Risk | Plan |
|---|---|
| Two requests or decisions arrive at once and corrupt the result | Lock rows and add database constraints, then test with real parallel requests |
| An employee reads or changes someone else's request | Filter every query by user, test each endpoint as the wrong person |
| Screen and server disagree on rules such as day counts | Calculate in the backend only, the screen asks for a preview |
| Docker works only on my machine | Test from a clean clone |

### Verification

Walk through the whole journey in a browser as both roles, call the API directly for things the screen
hides, and read the database rows afterwards. Automated backend tests cover rules and access.

### Planned stack

Next.js frontend, Django REST Framework API, PostgreSQL, Docker Compose.

## Task board

See [TASKS.md](TASKS.md). Its git history shows how the work progressed.
