"""Walks through the QA scenarios in a real browser against the running containers.

It starts by DELETING the demo requests (seed_demo --reset). Run from the repository root
while the app is up:  python docs/evidence/walkthrough.py
Needs: pip install playwright && playwright install chromium
"""

import json
import subprocess
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

APP = "http://localhost:3000"
PASSWORD = "Demo-leave-2026"
SHOTS = Path(__file__).parent
MONDAY = date.today() + timedelta(days=7 - date.today().weekday())
results = []


def compose(*args):
    return subprocess.run(["docker", "compose", *args], check=True, capture_output=True, text=True).stdout


def sql(query):
    return compose("exec", "-T", "db", "psql", "-U", "leavebook", "-d", "leavebook", "-Atc", query).strip()


def day(week, weekday=0):
    """A date counted from next Monday, the same way the sample data does it."""
    return (MONDAY + timedelta(weeks=week, days=weekday)).isoformat()


def scenario(name):
    def run(function):
        try:
            results.append((name, "PASS", function()))
        except Exception as error:
            results.append((name, "FAIL", str(error).splitlines()[0][:300]))
        print(*results[-1], sep=" | ", flush=True)
    return run


with sync_playwright() as playwright:
    browser = playwright.chromium.launch()

    def person(email):
        page = browser.new_context(viewport={"width": 1280, "height": 860}).new_page()
        page.set_default_timeout(8000)
        if email:
            sign_in(page, email)
        return page

    def sign_in(page, email, password=PASSWORD, open_page=True):
        if open_page:
            page.goto(f"{APP}/login")
        page.fill("#email", f"{email}@example.com")
        page.fill("#password", password)
        page.keyboard.press("Enter")
        if password == PASSWORD:
            page.wait_for_selector(".topbar")

    def call(page, method, path, body=None, csrf=True):
        """A direct API call with this person's own cookies, skipping the screens."""
        cookies = {c["name"]: c["value"] for c in page.context.cookies()}
        headers = {"X-CSRFToken": cookies.get("csrftoken", ""), "Origin": APP} if csrf else {}
        response = page.request.fetch(f"{APP}/api{path}", method=method, data=body, headers=headers)
        text = response.text()
        return response.status, json.loads(text) if text else None

    def dates(page, start, end, kind="annual"):
        page.goto(f"{APP}/requests/new")
        page.check(f"[value={kind}]")
        page.fill("#start", start)
        page.fill("#end", end)

    def send(page, start, end, kind="annual", reason=""):
        dates(page, start, end, kind)
        page.fill("#reason", reason)
        page.click("button.primary")
        page.wait_for_url("**/requests/*?sent=1")
        return int(page.url.split("/")[-1].split("?")[0])

    def decide(page, pk, button, note=""):
        page.goto(f"{APP}/requests/{pk}")
        if note:
            page.fill("#note", note)
        page.click(f"button:text-is('{button}')")
        page.click(f"button:text-is('Yes, {button.lower()}')")

    def status(pk):
        return sql(f"select status from leave_leaverequest where id={pk}")

    def shot(page, name):
        page.screenshot(path=SHOTS / f"{name}.png", full_page=True)

    compose("exec", "-T", "backend", "python", "manage.py", "seed_demo", "--reset")

    @scenario("Q1 wrong password")
    def _():
        page = person(None)
        sign_in(page, "amelia.hart", "wrong")
        expect(page.locator(".notice.bad")).to_contain_text("do not match")
        assert page.url.endswith("/login")
        return page.inner_text(".notice.bad")

    @scenario("Q2 signed-out link, keyboard-only sign-in")
    def _():
        page = person(None)
        page.goto(f"{APP}/requests/new")
        page.wait_for_url("**/login?next=*")
        page.wait_for_selector("button.primary:enabled")
        page.keyboard.type("amelia.hart@example.com")
        page.keyboard.press("Tab")
        page.keyboard.type(PASSWORD)
        page.keyboard.press("Enter")
        page.wait_for_url("**/requests/new")
        return "returned to /requests/new"

    amelia, ben = person("amelia.hart"), person("ben.okoro")
    priya, daniel = person("priya.nair"), person("daniel.reyes")

    @scenario("Q3 empty form")
    def _():
        amelia.goto(f"{APP}/requests/new")
        amelia.click("button.primary")
        expect(amelia.locator(".field-error")).to_have_count(2)
        assert amelia.evaluate("document.activeElement.id") == "start"
        return "; ".join(amelia.locator(".field-error").all_inner_texts())

    @scenario("Q4 dates that break a rule")
    def _():
        before, seen = sql("select count(*) from leave_leaverequest"), []
        for start, end in [(day(6, 2), day(6, 0)), (day(6, 5), day(6, 6)), (day(4, 1), day(4, 1)), (day(9), day(14))]:
            dates(amelia, start, end)
            expect(amelia.locator(".field-error")).to_have_count(1)
            amelia.click("button.primary")
            amelia.wait_for_selector("button.primary:enabled")
            seen.append(amelia.inner_text(".field-error"))
        shot(amelia, "q4-not-enough-balance")
        assert sql("select count(*) from leave_leaverequest") == before
        return " / ".join(seen) + " / no rows added"

    first = {}

    @scenario("Q5 request across New Year")
    def _():
        year = date.today().year
        dates(amelia, f"{year}-12-28", f"{year + 1}-01-05")
        amelia.wait_for_selector(".planner")
        shot(amelia, "q5-request-form")
        text = amelia.inner_text(".effect > p")
        first["pk"] = send(amelia, f"{year}-12-28", f"{year + 1}-01-05", reason="Visiting parents")
        expect(amelia.locator(".outcome")).to_contain_text("Waiting for Priya Nair")
        assert status(first["pk"]) == "pending"
        return f"{text} Database: pending"

    @scenario("Q6 only the right manager sees it")
    def _():
        priya.goto(f"{APP}/review")
        expect(priya.locator(f"a[href='/requests/{first['pk']}']")).to_be_visible()
        shot(priya, "q6-manager-queue")
        daniel.goto(f"{APP}/review")
        daniel.wait_for_selector(".requests")
        assert "Amelia" not in daniel.inner_text("main")
        daniel.goto(f"{APP}/requests/{first['pk']}")
        expect(daniel.locator("h1")).to_have_text("Request not found")
        return "Priya sees it, Daniel gets 'Request not found'"

    @scenario("Q7 reject without a reason")
    def _():
        priya.goto(f"{APP}/requests/{first['pk']}")
        priya.click("button:text-is('Reject')")
        expect(priya.locator("#note-error")).to_be_visible()
        assert status(first["pk"]) == "pending"
        return priya.inner_text("#note-error") + " Database: still pending"

    @scenario("Q8 reject with a reason, employee returns")
    def _():
        decide(priya, first["pk"], "Reject", "We need cover that week. Could you start on 4 January?")
        expect(priya.locator(".notice.good")).to_contain_text("Rejected")
        amelia.click("text=Sign out")
        amelia.wait_for_url("**/login")
        sign_in(amelia, "amelia.hart")
        amelia.goto(f"{APP}/requests/{first['pk']}")
        expect(amelia.locator(".outcome")).to_contain_text("Priya Nair rejected")
        expect(amelia.locator(".history")).to_contain_text("We need cover that week")
        shot(amelia, "q8-employee-sees-rejection")
        _, balances = call(amelia, "GET", "/balance")
        assert balances[0]["available"] == 22
        row = sql(f"select action, note from leave_requestevent where request_id={first['pk']} order by id desc limit 1")
        return f"Database: {row}. Balance back to 22"

    @scenario("Q9 approve with a team clash visible")
    def _():
        pk = int(sql("select r.id from leave_leaverequest r join leave_user u on u.id=employee_id where u.name='Ben Okoro' and status='pending'"))
        priya.goto(f"{APP}/requests/{pk}")
        expect(priya.locator(".away")).to_contain_text("Amelia Hart is away")
        shot(priya, "q9-manager-decides")
        decide(priya, pk, "Approve")
        expect(priya.locator(".notice.good")).to_contain_text("Approved")
        ben.goto(f"{APP}/requests/{pk}")
        expect(ben.locator(".outcome")).to_have_text("Priya Nair approved this leave.")
        assert "Amelia" not in ben.inner_text("main")
        assert status(pk) == "approved"
        first["approved"] = pk
        return "Ben sees the approval and nothing about Amelia. Database: approved"

    @scenario("Q10 two tabs decide differently")
    def _():
        pk = send(ben, day(10), day(10, 1))
        other = priya.context.new_page()
        other.goto(f"{APP}/requests/{pk}")
        other.fill("#note", "Too busy")
        decide(priya, pk, "Approve")
        expect(priya.locator(".notice.good")).to_be_visible()
        # Straight to the API from the stale tab: it must not overwrite the approval.
        code, body = call(other, "POST", f"/leave-requests/{pk}/reject", {"note": "Too busy"})
        assert code == 409 and status(pk) == "approved"
        return f"409: {body['detail']}"

    @scenario("Q11 cancel pending and approved leave")
    def _():
        pending = send(ben, day(12), day(12))
        for pk in (pending, first["approved"]):
            ben.goto(f"{APP}/requests/{pk}")
            ben.click("button:text-is('Cancel request')")
            ben.click("text=Yes, cancel it")
            expect(ben.locator(".outcome")).to_contain_text("You cancelled")
            assert status(pk) == "cancelled"
        priya.goto(f"{APP}/requests/{first['approved']}")
        expect(priya.locator(".outcome")).to_contain_text("Ben Okoro cancelled")
        return "Both cancelled, manager sees who did it"

    @scenario("Q12 sick leave reported afterwards")
    def _():
        last_friday = day(-2, 4)
        pk = send(amelia, last_friday, last_friday, "sick")
        dates(amelia, last_friday, last_friday, "annual")
        expect(amelia.locator(".field-error")).to_contain_text("Only sick leave")
        return f"request {pk} saved, the same date as annual leave is refused"

    @scenario("Q13 double click on send")
    def _():
        dates(amelia, day(11), day(11, 1))
        amelia.wait_for_selector(".planner")
        amelia.dblclick("button.primary")
        amelia.wait_for_url("**/requests/*?sent=1")
        count = sql(f"select count(*) from leave_leaverequest where start_date='{day(11)}'")
        assert count == "1"
        return "1 row in the database"

    @scenario("Q14 access rules, straight to the API")
    def _():
        pk = first["pk"]
        own = int(sql("select max(r.id) from leave_leaverequest r join leave_user u on u.id=employee_id where u.name='Amelia Hart' and status='pending'"))
        nobody = person(None)
        checks = {
            "no session": (call(nobody, "GET", "/leave-requests")[0], 401),
            "approve own": (call(amelia, "POST", f"/leave-requests/{own}/approve", {})[0], 403),
            "read a colleague's": (call(ben, "GET", f"/leave-requests/{pk}")[0], 404),
            "cancel a colleague's": (call(ben, "POST", f"/leave-requests/{own}/cancel", {})[0], 404),
            "other team's manager": (call(daniel, "POST", f"/leave-requests/{own}/approve", {})[0], 404),
            "manager requests leave": (call(priya, "POST", "/leave-requests", {})[0], 403),
            "no CSRF token": (call(amelia, "POST", f"/leave-requests/{own}/cancel", {}, csrf=False)[0], 403),
        }
        assert all(got == wanted for got, wanted in checks.values()), checks
        assert status(own) == "pending"
        return ", ".join(f"{name} {got}" for name, (got, _) in checks.items())

    @scenario("Q15 wrong area for the role")
    def _():
        priya.goto(f"{APP}/requests/new")
        priya.wait_for_url("**/review")
        ben.goto(f"{APP}/review")
        ben.wait_for_url("**/requests")
        return "each is sent to their own start page"

    @scenario("Q21 a returning employee notices a decision")
    def _():
        pk = send(ben, day(13), day(13))
        decide(priya, pk, "Approve")
        expect(priya.locator(".notice.good")).to_be_visible()
        ben.click("text=Sign out")
        ben.wait_for_url("**/login")
        sign_in(ben, "ben.okoro")
        row = ben.locator("li", has=ben.locator(f"a[href='/requests/{pk}']"))
        expect(row.locator(".new")).to_be_visible()
        shot(ben, "q21-new-decision")
        with ben.expect_response("**/read"):
            row.locator("a").click()
        ben.click("text=Back to my leave")
        expect(row).to_be_visible()
        expect(row.locator(".new")).to_have_count(0)
        assert sql(f"select decision_unread from leave_leaverequest where id={pk}") == "f"
        return "Marker shown after signing in again, gone after opening. Database: read"

    @scenario("Q16 session ends while working")
    def _():
        ben.goto(f"{APP}/requests/{first['approved']}")
        ben.wait_for_selector(".outcome")
        sql("delete from django_session")
        ben.evaluate("window.dispatchEvent(new Event('focus'))")
        ben.wait_for_url("**/login?*expired=1*")
        shown = ben.inner_text(".notice")
        sign_in(ben, "ben.okoro", open_page=False)
        ben.wait_for_url(f"**/requests/{first['approved']}")
        return f"{shown} Then back on the same request"

    @scenario("Q17 server unavailable")
    def _():
        compose("stop", "backend")
        ben.goto(f"{APP}/requests")
        expect(ben.locator(".notice.bad")).to_be_visible(timeout=40000)
        shown = ben.inner_text(".notice.bad p")
        compose("up", "-d", "--wait", "backend")
        ben.get_by_role("button", name="Try again").click()
        expect(ben.locator(".balance").first).to_be_visible()
        return f"{shown} 'Try again' then works"

    @scenario("Q18 data survives removing the containers")
    def _():
        query = "select count(*), max(id) from leave_leaverequest"
        before = sql(query)
        compose("down")
        compose("up", "-d", "--wait")
        assert sql(query) == before
        assert "nothing changed" in compose("logs", "backend")
        return f"rows and last id before and after: {before}"

    browser.close()

passed = sum(outcome == "PASS" for _, outcome, _ in results)
print(f"{passed} of {len(results)} passed")
