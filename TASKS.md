# Task board

Status values: `planned`, `in progress`, `done`. This file is updated as work moves, so
`git log -p TASKS.md` is the dated history of the board.

| ID | Task | Outcome | Done when | Depends on | Status |
|---|---|---|---|---|---|
| T1 | Plan | Agreed scope, rules and risks | Plan is committed before any code | - | done |
| T2 | Data model | Users, requests and history stored in PostgreSQL | Migrations run on an empty database, constraints reject bad rows | T1 | planned |
| T3 | Sign-in and roles | Only signed-in people get in, each role sees its own area | Wrong password, no session and wrong role are all refused by the API | T2 | planned |
| T4 | Leave rules and API | Request, approve, reject, cancel | Automated tests pass for rules, access and simultaneous actions | T3 | planned |
| T5 | Sample data | A reviewer can start straight away | Running it twice changes nothing | T4 | planned |
| T6 | Frontend base and sign-in | Navigation, styles, session handling | Can sign in and out with the keyboard only | T3 | planned |
| T7 | Employee screens | Request leave, follow it, cancel it | Every state in the journey has a screen | T4, T6 | planned |
| T8 | Manager screens | Queue, context, decision | Approve and reject both work and are visible to the employee | T7 | planned |
| T9 | Unread decisions (branch and pull request) | A returning employee notices a new decision | Marker appears after a decision, disappears once opened, survives sign-out | T8 | planned |
| T10 | Docker | One command starts everything | Works from a clean clone, data survives a restart | T5, T8 | planned |
| T11 | QA | Executed scenarios with evidence | Table filled in, defects fixed and retested | T10 | planned |
| T12 | Handover | README lets a reviewer run it unaided | Every instruction followed from a clean clone | T11 | planned |

## Ideas

| ID | Idea | Why it might matter | Status |
|---|---|---|---|
| I1 | Public holidays | Day counts are wrong in holiday weeks without them | idea |
| I2 | Half days | Common for appointments | idea |
| I3 | Email notifications | People would not need to open the app to learn the outcome | idea |
| I4 | Team calendar | Managers could plan ahead, not only per request | idea |
| I5 | Stand-in approver | Requests stall when a manager is away | idea |
| I6 | Leave for managers | Managers take time off too | idea |
| I7 | Account administration screen | Joiners, leavers, team moves, allowances | idea |
| I8 | Password reset | Needed before real use | idea |
| I9 | Warn the manager when a decision leaves the team short | Requires a minimum-cover rule per team | idea |
