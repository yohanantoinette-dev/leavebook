# Leavebook

A leave-management app for employees and their managers. An employee requests time off, their manager
approves or rejects it, and the employee can come back later and see what was decided, by whom and why.

| What a manager sees when deciding | What the employee sees afterwards |
|---|---|
| ![Manager decision page](docs/evidence/q9-manager-decides.png) | ![Employee sees a rejection](docs/evidence/q8-employee-sees-rejection.png) |

**Contents:** [1 Run it](#1-run-it) · [2 Status](#2-what-works-and-what-does-not) ·
[3 Journey and rules](#3-journey-and-rules) · [4 How it is built](#4-how-it-is-built) ·
[5 Initial plan](#5-initial-plan-written-before-coding) · [6 Changes to the plan](#6-changes-to-the-plan) ·
[7 Decision log](#7-decision-log) · [8 QA record](#8-qa-record) · [9 Defects](#9-defects-fixes-and-retests) ·
[10 Limitations](#10-limitations) · [11 Tracker and pull request](#11-tracker-history-and-pull-request) ·
[12 Effort and AI](#12-effort-and-ai)

## 1. Run it

**You need:** Git and Docker with Compose v2 (`docker compose version`). Nothing else: Python, Node and
PostgreSQL run inside the containers. Ports 3000 and 8000 must be free, or change them in `.env`.

```sh
git clone https://github.com/yohanantoinette-dev/leavebook.git
cd leavebook
cp .env.example .env          # PowerShell: Copy-Item .env.example .env
docker compose up --build --wait
```

Open **http://localhost:3000**. Use `localhost` or `127.0.0.1`; sign-in is refused from other addresses.

| Sign in as | Role | Team |
|---|---|---|
| `amelia.hart@example.com` | Employee | Priya's |
| `ben.okoro@example.com` | Employee | Priya's |
| `chloe.martin@example.com` | Employee | Daniel's |
| `priya.nair@example.com` | Manager | Amelia and Ben |
| `daniel.reyes@example.com` | Manager | Chloe |

The password for all five is `Demo-leave-2026`. These are synthetic accounts for assessment only.

**Try this:** sign in as Amelia and request leave. In a private window sign in as Priya and reject it with a
note. Go back to Amelia and open the request.

**What runs by itself** each time the backend starts: database migrations, then sample data. The sample
data is only created if the demo accounts do not exist, so restarts never duplicate or overwrite anything.

| To do this | Run |
|---|---|
| Stop, keep the data | `docker compose down` |
| Start again | `docker compose up --wait` |
| **Delete the demo requests** and recreate the samples | `docker compose exec backend python manage.py seed_demo --reset` |
| **Delete the whole database** | `docker compose down -v` |
| Run the backend tests (uses a separate temporary database) | `docker compose exec backend python manage.py test` |
| See what the backend is doing | `docker compose logs -f backend` |
| Look at the stored rows | `docker compose exec db psql -U leavebook -c "select id, status from leave_leaverequest"` |
| Check the API directly | http://localhost:8000/api/health |

Every setting is listed and explained in [.env.example](.env.example). If you change `POSTGRES_*` after
the first start, the existing database keeps its old password, so reset it with `down -v`.

## 2. What works and what does not

| State | What |
|---|---|
| Working and verified | Sign-in, requests, approval, rejection, cancelling, history, balances, access rules, simultaneous actions, data kept over restarts (section 8) |
| Not verified | Browsers other than Chromium. Screen readers. Windows |
| Not built | Everything marked as an idea in [TASKS.md](TASKS.md) and listed in section 10 |

**Docker, exactly what was checked:** the scripted QA in section 8 ran from a clean clone with these Dockerfiles and
this `compose.yaml`. Docker Hub was not reachable on that machine, so `python:3.13-slim`, `node:22-slim` and
`postgres:16-alpine` were replaced by local stand-ins with Python 3.13, Node 22 and PostgreSQL 16.

With the official images, I built and started the app on a MacBook Pro (Apple silicon, macOS 27.0.1) with Docker
Desktop on 17 December 2026. All services started and I used the app in the browser. The first try on this Mac failed, see section 9.

**Clean-checkout check:** on 21 December 2026 I cloned the repository from GitHub into a new folder on the same Mac and
followed section 1 word for word. It started without changes and the demo accounts worked.

## 3. Journey and rules

| Step | Employee | Manager |
|---|---|---|
| 1 | Sees days left and own requests | |
| 2 | Chooses type and dates, sees the working days and any problem before sending | |
| 3 | Sends it: saved as pending, days are held | Request appears in the queue, longest waiting first |
| 4 | Can cancel | Opens it: reason, balance, who else in the team is away |
| 5 | | Approves, or rejects with a reason |
| 6 | Returns, is told there is a new decision, and sees the outcome, who, when and the note | Sees it under decided requests |

A request is always in one state:

```mermaid
stateDiagram-v2
    [*] --> pending: employee sends
    pending --> approved: manager approves
    pending --> rejected: manager rejects, reason needed
    pending --> cancelled: employee cancels
    approved --> cancelled: employee cancels before the first day
```

These rules are proposals for this exercise. All of them are enforced by the backend.

| Rule | Detail |
|---|---|
| Working days | Monday to Friday, both ends included. A request with no working day is refused |
| Allowance | 22 days of annual leave per calendar year. A request over New Year is split between both years |
| Holding days | Pending and approved annual leave both count. Rejecting or cancelling gives the days back |
| Leave types | Annual leave and sick leave. Sick leave never uses annual leave, but still needs a decision |
| Dates | Annual leave starts today or later. Sick leave can start up to 30 days ago. All end by 31 December next year |
| Overlap | One person cannot have two active requests that share a day |
| Decisions | Only by the employee's own manager, only while pending, and final. Rejecting needs a reason |
| Cancelling | Only by the owner: any time while pending, and after approval until the day before it starts |
| Editing | Not possible. Cancel and send a new one |

| Who | Can see | Can do |
|---|---|---|
| Not signed in | Nothing (401) | Sign in |
| Employee | Own requests and balance. A colleague's request answers 404 | Request, cancel own. Deciding answers 403 |
| Manager | Requests of direct reports, their balance and overlapping team leave. Other teams answer 404 | Approve, reject. Requesting answers 403 |

404 is used instead of 403 for other people's requests, so the answer does not confirm that they exist.

**Assumptions:** those in section 5, plus: people use a desktop browser.

## 4. How it is built

```
Browser --> frontend (Next.js, port 3000) --/api/*--> backend (Django, port 8000) --> PostgreSQL 16
```

| Part | Choice | Why |
|---|---|---|
| Frontend | Next.js 16, React 19, TypeScript | Matches the team's stack. Gives routing and the `/api` forwarding. Plain CSS, no UI library, because there are few screens |
| Backend | Django 6.1, Django REST Framework | Matches the team's stack. Migrations, password hashing, sessions and CSRF protection are included and proven |
| Database | PostgreSQL 16 | Required. Row locks and the overlap constraint are used, not only storage |

| Where | What |
|---|---|
| `backend/leave/rules.py` | Every leave rule: day counts, balance, date checks |
| `backend/leave/services.py` | Every change to a request, each in one transaction |
| `backend/leave/views.py` | Endpoints. `_visible_to()` is the access rule |
| `backend/leave/models.py` | Tables and database constraints |
| `backend/leave/tests.py` | Automated tests |
| `frontend/app/` | One folder per page |
| `frontend/lib/` | API calls, session, date formatting |
| `frontend/components/` | Page frame, request list, week planner, confirm button |

| Endpoint | Who | Purpose |
|---|---|---|
| `GET /api/auth/session` | Anyone | Who is signed in. Sets the CSRF cookie |
| `POST /api/auth/login`, `/logout` | Anyone, signed in | |
| `GET /api/balance` | Employee | This year and next |
| `GET /api/leave-requests?status=` | Both | Own, or the team's |
| `POST /api/leave-requests` | Employee | Send a request |
| `GET /api/leave-requests/preview` | Employee | Same checks, saves nothing |
| `GET /api/leave-requests/<id>` | Both | One request with its history |
| `POST /api/leave-requests/<id>/approve`, `/reject` | Manager | Decide |
| `POST /api/leave-requests/<id>/cancel` | Employee | Cancel |
| `POST /api/leave-requests/<id>/read` | Employee | Mark the decision as read |

## 5. Initial plan (written before coding)

Kept word for word from the [first commit](https://github.com/yohanantoinette-dev/leavebook/commits/main/README.md). What changed later is in section 6.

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

## 6. Changes to the plan

| Plan | What happened |
|---|---|
| Q1 to Q9 | All kept |
| Cross-year requests were not considered | Found while writing the balance rule. Days are now counted per year (D6) |
| Nothing said about how far ahead or back | Added limits: end of next year, 30 days back for sick leave |
| Annual, sick and unpaid leave | Unpaid leave was removed to keep the choice simple. The list of types is checked by Django and not by the database, so no tables changed |
| 20 days of annual leave | Raised to 22, the standard entitlement in Mauritius (20 days plus 2 additional days). A migration moves existing accounts from 20 to 22 and leaves other amounts alone |
| T9 on a branch | Kept last so that the core workflow was complete and tested without it. All scenarios were run again on the branch |

## 7. Decision log

| # | Decision | Alternatives and why not | Effect on people | Checked by |
|---|---|---|---|---|
| D1 | Sign-in uses a server session in an HttpOnly cookie | A token in browser storage can be read by injected scripts and is hard to revoke | Signing out really ends access. Sessions last 8 hours | Q1, Q2, Q16, tests |
| D2 | The browser only talks to the frontend, which forwards `/api` | Two public addresses need CORS and cross-site cookie settings | None visible, fewer ways to misconfigure | All of section 8 |
| D3 | CSRF token on every change, sign-in included | Relying on SameSite cookies alone is one layer only | None visible | Q14, tests |
| D4 | Only the direct manager decides | Any manager: unclear responsibility, wider access to private reasons | Employees know who will answer | Q6, Q14 |
| D5 | Pending requests hold the days | Checking at approval: the manager discovers the problem, not the employee | The number of days left can be trusted | Tests |
| D6 | Count days per calendar year | Refusing requests over New Year would block the most common holiday | One request for one holiday | Q5 |
| D7 | A reason is required to reject, optional to approve | Always required slows down easy approvals | An employee never gets an unexplained no | Q7 |
| D8 | Decisions are final | Letting a manager reverse an approval could ruin booked travel without a conversation | Approved means approved. Each button asks once more first | Q10 |
| D9 | No editing | Edits need versioning and a second review | The manager decides on exactly what was sent | By design |
| D10 | Rules live only in the backend, the form asks for a preview | Copying them to the browser means two versions that drift apart | What the form says is what happens on sending | Tests, Q4, Q5 |
| D11 | Row locks, plus constraints in PostgreSQL | Checking in Python alone fails when two requests arrive together | No double booking, no double decision | Q10, Q13, tests |
| D12 | Separate history table, rows are only added | Storing only the latest decision loses the story | Employee and manager read the same record | Q8, Q11 |
| D13 | Managers see names and dates of overlapping leave, employees do not | A public team calendar raises privacy questions nobody has answered here | Better decisions without exposing colleagues | Q9 |
| D14 | Working days are calculated, not stored | Storing would be needed once holidays can change later | None today | Tests |
| D15 | Sign-in attempts limited to 10 a minute per email | Per IP address would count everyone together behind the frontend | Guessing is slow. Someone could block an account for a minute | Tests |
| D16 | Manager accounts cannot request leave | Needs an answer to who approves a manager | A real gap, see section 10 | Q14 |

| D17 | A new decision is marked until the employee opens it, through its own call | Marking it while loading the page would let a background refresh clear it unseen | People notice an answer without remembering to look | Q21, tests |

## 8. QA record

Run on 16 December 2026 in Chromium against the Docker containers, from a clean clone, starting from the
sample data. The steps were carried out by a script that operates the real screens, calls the API directly and reads
the database: [walkthrough.py](docs/evidence/walkthrough.py).
Final result: 19 of 19 passed.

**Repeated by hand** on my Mac, against the official images:

| # | Date | What I saw |
|---|---|---|
| Q21 | 17 December 2026 | As Ben I sent a request, as Priya I approved it. The "New" label was there when Ben signed in again and gone after opening the request |
| Q4 | 19 to 20 December 2026 | Weekend dates and a request longer than the balance: a clear message each time, nothing sent |
| Q7 | 19 to 20 December 2026 | Reject with an empty note: refused, asked for a reason, request still waiting |
| Q8 | 19 to 20 December 2026 | Rejected with a note. As Amelia: "Rejected", Priya's name, the note, and her days back in the balance |
| Q9 | 19 to 20 December 2026 | Priya saw that Amelia was away the same week and approved. Ben saw the approval and nothing about Amelia |
| Q11 | 19 to 20 December 2026 | Ben cancelled a waiting request: shown as cancelled by him, and Priya saw that he cancelled it |
| Q18 | 19 to 20 December 2026 | `docker compose down`, then `up --wait`: all requests still there after signing in again |
| Q6, Q14 | 19 to 20 December 2026 | Amelia's request address opened as Daniel: "Request not found" |
| Q10 | 19 to 20 December 2026 | Same request open in two tabs as Priya. Approved in one, rejected in the other: told it was already approved, nothing changed |
| Q12 | 19 to 20 December 2026 | Sick leave for a past Friday accepted, the same date as annual leave refused |
| Q15 | 19 to 20 December 2026 | Priya opening the request form was sent back to her team page |
| Q17 | 19 to 20 December 2026 | Backend stopped: a readable error. Backend started again, Try again worked |
| Database | 20 December 2026 | After Q9, the history table had the approval row with Priya Nair as the actor, and the request row was `approved` |

All of them behaved as expected. No new defects were found by hand.

| # | Scenario and starting point | Steps and test data | Expected | Actual | Result |
|---|---|---|---|---|---|
| Q1 | Wrong password | Amelia's email, password `wrong` | Stays on sign-in with a clear message that does not say which part is wrong | "That email and password do not match." | Pass |
| Q2 | Signed out, opens a link, no mouse | Open `/requests/new`, sign in with the keyboard only | Arrives on the linked page | Returned to `/requests/new` | Pass |
| Q3 | Empty form | Press send | Both dates flagged, first one focused | "Choose the first day." "Choose the last day.", focus on first | Pass |
| Q4 | Dates that break a rule, Amelia has approved leave 18 to 22 January | End before start; a weekend; 19 January; 22 February to 29 March | A specific message each time, nothing saved | Four messages, [26 days asked, 15 available](docs/evidence/q4-not-enough-balance.png). Row count unchanged | Pass |
| Q5 | Request across New Year | Annual leave, 28 December to 5 January | 4 days from this year, 3 from next | ["7 working days. 4 from 2026, which leaves 18. 3 from 2027, which leaves 12."](docs/evidence/q5-request-form.png) Row is `pending` | Pass |
| Q6 | Who sees the request from Q5 | Priya and Daniel open their queue, Daniel opens the address directly | Only Priya sees it | [In Priya's queue](docs/evidence/q6-manager-queue.png). Daniel gets "Request not found" | Pass |
| Q7 | Reject without a reason | Priya presses reject with an empty note | Refused, still pending | "Give a reason so Amelia knows why." Row is `pending` | Pass |
| Q8 | **Full journey, rejection** | Priya rejects with a note. Amelia signs out, signs in and opens the request | Outcome, person, note. Days returned | [All shown](docs/evidence/q8-employee-sees-rejection.png). Event row `rejected` with the note. 22 days available again | Pass |
| Q9 | **Full journey, approval** with a clash | Priya opens Ben's request for 20 to 25 January and approves. Ben opens it | Priya is told Amelia is away. Ben sees the approval and nothing about Amelia | [Clash shown](docs/evidence/q9-manager-decides.png). Row is `approved` | Pass |
| Q10 | Two tabs decide differently | Approve in one tab, reject from the other | The second changes nothing | 409 "This request was already approved by Priya Nair. Nothing was changed." | Pass |
| Q11 | Cancelling | Ben cancels one pending and one approved future request | Both cancelled, Priya sees who did it | As expected, both rows `cancelled` | Pass |
| Q12 | Sick leave after the event | A past Friday as sick, then as annual leave | First saved, second refused | As expected | Pass |
| Q13 | Impatient double click on send | Double click | One request | 1 row | Pass |
| Q14 | Access rules without the screens | API calls as the wrong person | Refused, nothing changed | No session 401. Approve own 403. Read or cancel a colleague's 404. Other team's manager 404. Manager requesting 403. No CSRF token 403. Row still `pending` | Pass |
| Q15 | Page for the other role | Priya opens the form, Ben opens the queue | Sent to their own start page | As expected | Pass |
| Q16 | Session ends while working | Delete all sessions in the database, return to the tab | Told why, then back to the same page | "Your session ended. Sign in to carry on.", then the same request | Pass |
| Q17 | Backend stopped | Stop it, open the page, start it, press Try again | Readable message, recovery without reloading | As expected | Pass |
| Q18 | Restart | `docker compose down`, then `up` | Same rows, samples not duplicated | 12 rows, last id 18 before and after | Pass |
| Q21 | **A returning employee notices a decision** | Priya approves while Ben is away. Ben signs in again, opens it, goes back | "New" label until opened | [Label shown](docs/evidence/q21-new-decision.png), gone after opening. Row marked as read | Pass |
| Q19 | Firefox, Safari, screen reader | | | | Not tested |
| Q20 | Official Docker Hub images, on a Mac | `docker compose up --build --wait` | All services healthy, app usable | As expected after the fix in section 9 | Pass |

**Automated tests:** 35 pass, in the container and outside. Three of them start real simultaneous threads. To be
sure these tests prove something, the row locks were removed on purpose: all three failed. With the locks
back, they pass.

## 9. Defects, fixes and retests

| Found by | Defect | Fix | Retest |
|---|---|---|---|
| Automated tests | Some error messages were sent as text and others as a list, so a screen could show only the first letter | Always a list | Tests pass |
| Container log | The web server logged an error at every start because it tried to write to a missing home folder | Switched off that unused feature (`--no-control-socket`) | Log is clean |
| Looking at the screens | Dates read "Mon 15 Feb to Tue, 16 Feb", with a stray comma | One format for both ends | Screenshots |
| Q16 | After a session ended, the explanation was sometimes missing, because two redirects raced each other | Only the page frame redirects now | Q16 passes |
| Running it on a Mac | The backend never became healthy: `start.sh: Permission denied`. The project files could be read only by their owner, and the container runs as another user | The Dockerfile now gives the files to that user | Same error recreated with owner-only files, then a clean start with the fix |
| Q4 | "You already have a approved request" | Reworded | Q4 passes |
| Q17 | Failed because the check clicked a sentence, not the button. Not a defect in the app | Corrected the check | Q17 passes |

After the last fix, every scenario was run again, not only the failed ones.

## 10. Limitations

| Limitation | Effect | What it would take |
|---|---|---|
| No public holidays | Holiday weeks count too many days | A holiday table per country, and storing the day count on each request |
| Full days only | Appointments cost a whole day | Half-day flags on the first and last day |
| No emails | People must open the app | A background worker and an email service |
| Managers cannot request leave, and nobody stands in for them | Requests wait while a manager is away | Deputies, or a second level of approval |
| No screens for accounts, teams, allowances or password reset | Changes need a developer | An administration area |
| If a request form is open when the session ends, what was typed is lost | Retyping one form | Keeping a draft |
| Lists are not split into pages | Slow after some hundreds of requests | Paging in the API |
| Sign-in limit is kept in memory | Resets on restart, works for one backend process only | A shared cache |
| Runs on HTTP for local use | Not safe on the internet as it is | HTTPS, `COOKIE_SECURE=true`, real secrets, backups |

## 11. Tracker history and pull request

The board is [TASKS.md](TASKS.md). It was created before any code and updated during the work, so its
[commit history](https://github.com/yohanantoinette-dev/leavebook/commits/main/TASKS.md) shows the dated progress. Ideas that were not built are marked there.

Task T9 was built on a branch, reviewed and merged in
[pull request #1](https://github.com/yohanantoinette-dev/leavebook/pull/1).

## 12. Effort and AI

| | |
|---|---|
| Time spent | About 7 hours over 16 to 21 December: setup and Docker on my Mac, reviewing and merging the pull request, manual testing, and the final checks |
| Tool | Claude (Anthropic) |
| What it did | Drafted the plan and rules, wrote the code, tests and this README, and ran the QA in section 8 on 16 December 2026. The commits dated 16 December 2026 contain its work, committed under my name |
| What I checked and changed | Ran the app on my own computer and found that the backend did not start there (section 9). Raised annual leave from 20 to 22 days and removed unpaid leave (section 6). Opened and merged pull request #1 and tested its result by hand (Q21). Repeated the main scenarios by hand and checked the saved data in the database (section 8), and did the clean-checkout check |
