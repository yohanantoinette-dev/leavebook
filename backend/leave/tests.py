from datetime import date, timedelta
from threading import Barrier, Thread
from unittest.mock import patch

from django.core.cache import cache
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from . import rules, services
from .models import LeaveRequest, RequestEvent, User

# A Monday. Every rule that depends on "today" is tested as if it were this day.
TODAY = date(2026, 6, 1)
URL = "/api/leave-requests"
# The real password hash is slow on purpose. Tests do not need that.
fast_passwords = override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"]
)


def make_people(case):
    cache.clear()
    make = User.objects.create_user
    case.manager = make("m1@example.com", "pw-m1", name="Mia", role="manager")
    case.other_manager = make("m2@example.com", "pw-m2", name="Omar", role="manager")
    case.employee = make("e1@example.com", "pw-e1", name="Eve", role="employee", manager=case.manager)
    case.teammate = make("e2@example.com", "pw-e2", name="Tom", role="employee", manager=case.manager)
    case.outsider = make("e3@example.com", "pw-e3", name="Ola", role="employee", manager=case.other_manager)


@fast_passwords
class Base(TestCase):
    def setUp(self):
        patcher = patch("django.utils.timezone.localdate", return_value=TODAY)
        patcher.start()
        self.addCleanup(patcher.stop)
        make_people(self)

    def client_for(self, user):
        client = APIClient()
        client.force_login(user)
        return client

    def send(self, start, end, kind="annual", user=None, **extra):
        body = {"leave_type": kind, "start_date": start, "end_date": end, **extra}
        return self.client_for(user or self.employee).post(URL, body, format="json")

    def act(self, user, pk, action, **body):
        return self.client_for(user).post(f"{URL}/{pk}/{action}", body, format="json")


class SignInTests(Base):
    def login(self, client, email, password, token=None):
        headers = {"HTTP_X_CSRFTOKEN": token} if token else {}
        return client.post(
            "/api/auth/login", {"email": email, "password": password}, format="json", **headers
        )

    def test_sign_in_and_out(self):
        client = APIClient()
        self.assertIsNone(client.get("/api/auth/session").data["user"])
        response = self.login(client, "E1@example.com", "pw-e1")
        self.assertEqual(response.data["user"]["role"], "employee")
        self.assertEqual(client.get(URL).status_code, 200)
        self.assertEqual(client.post("/api/auth/logout").status_code, 204)
        self.assertEqual(client.get(URL).status_code, 401)

    def test_unknown_email_and_wrong_password_look_the_same(self):
        wrong = self.login(APIClient(), "e1@example.com", "nope")
        unknown = self.login(APIClient(), "nobody@example.com", "nope")
        self.assertEqual((wrong.status_code, wrong.data), (unknown.status_code, unknown.data))
        self.assertEqual(wrong.status_code, 400)

    def test_inactive_account_cannot_sign_in(self):
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        self.assertEqual(self.login(APIClient(), "e1@example.com", "pw-e1").status_code, 400)

    def test_guessing_is_slowed_down(self):
        codes = [self.login(APIClient(), "e1@example.com", "nope").status_code for _ in range(11)]
        self.assertEqual(codes, [400] * 10 + [429])

    def test_changes_need_a_csrf_token(self):
        client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(self.login(client, "e1@example.com", "pw-e1").status_code, 403)
        client.get("/api/auth/session")
        token = client.cookies["csrftoken"].value
        self.assertEqual(self.login(client, "e1@example.com", "pw-e1", token).status_code, 200)
        self.assertEqual(client.post(URL, {}, format="json").status_code, 403)


class AccessTests(Base):
    def setUp(self):
        super().setUp()
        self.pk = self.send("2026-06-08", "2026-06-09").data["id"]

    def test_everything_needs_a_session(self):
        for path in [URL, f"{URL}/{self.pk}", f"{URL}/preview", "/api/balance"]:
            self.assertEqual(APIClient().get(path).status_code, 401, path)
        for action in ["approve", "reject", "cancel"]:
            self.assertEqual(APIClient().post(f"{URL}/{self.pk}/{action}").status_code, 401)

    def test_only_the_owner_and_their_manager_can_see_a_request(self):
        expected = {
            self.employee: 200, self.manager: 200,
            self.teammate: 404, self.outsider: 404, self.other_manager: 404,
        }
        for user, status in expected.items():
            self.assertEqual(
                self.client_for(user).get(f"{URL}/{self.pk}").status_code, status, user.name
            )
            self.assertEqual(
                len(self.client_for(user).get(URL).data), 1 if status == 200 else 0, user.name
            )

    def test_only_the_own_manager_can_decide(self):
        for action in ["approve", "reject"]:
            self.assertEqual(self.act(self.employee, self.pk, action, note="x").status_code, 403)
            self.assertEqual(self.act(self.other_manager, self.pk, action, note="x").status_code, 404)
        self.assertEqual(LeaveRequest.objects.get().status, "pending")

    def test_only_the_owner_can_cancel(self):
        self.assertEqual(self.act(self.manager, self.pk, "cancel").status_code, 403)
        self.assertEqual(self.act(self.teammate, self.pk, "cancel").status_code, 404)
        self.assertEqual(LeaveRequest.objects.get().status, "pending")

    def test_managers_cannot_request_leave(self):
        self.assertEqual(self.send("2026-06-15", "2026-06-15", user=self.manager).status_code, 403)

    def test_employee_never_receives_team_information(self):
        self.send("2026-06-08", "2026-06-08", user=self.teammate)
        data = self.client_for(self.employee).get(f"{URL}/{self.pk}").data
        self.assertNotIn("team_away", data)
        self.assertNotIn("Tom", str(data))


class RuleTests(Base):
    def refused(self, response, field, text):
        self.assertEqual(response.status_code, 400)
        self.assertIn(text, str(response.data[field][0]))

    def test_weekends_are_not_counted(self):
        # Friday to Tuesday
        self.assertEqual(self.send("2026-06-05", "2026-06-09").data["working_days"], 3)

    def test_bad_dates(self):
        self.refused(self.send("2026-06-09", "2026-06-08"), "end_date", "on or after")
        self.refused(self.send("2026-06-06", "2026-06-07"), "start_date", "weekend")
        self.refused(self.send("2026-05-29", "2026-06-02"), "start_date", "Only sick leave")
        self.refused(self.send("2027-12-31", "2028-01-03", "unpaid"), "end_date", "31 Dec 2027")
        self.refused(self.send("2026-02-30", "2026-03-01"), "start_date", "wrong format")
        self.assertEqual(self.send("2026-06-08", "2026-06-08", "party").status_code, 400)
        self.assertEqual(LeaveRequest.objects.count(), 0)

    def test_leave_can_start_today(self):
        self.assertEqual(self.send("2026-06-01", "2026-06-01").status_code, 201)

    def test_sick_leave_can_be_reported_afterwards_within_the_limit(self):
        self.assertEqual(self.send("2026-05-04", "2026-05-04", "sick").status_code, 201)
        self.refused(self.send("2026-05-01", "2026-05-01", "sick"), "start_date", "30 days")

    def test_pending_days_are_reserved_and_released(self):
        first = self.send("2026-06-08", "2026-06-26").data["id"]  # 15 days
        self.refused(self.send("2026-07-06", "2026-07-15"), "end_date", "7 available")  # 8 days
        self.act(self.manager, first, "reject", note="Too long")
        self.assertEqual(rules.balance(self.employee, 2026)["available"], 22)
        self.assertEqual(self.send("2026-07-06", "2026-07-15").status_code, 201)

    def test_exactly_the_remaining_balance_is_allowed(self):
        self.assertEqual(self.send("2026-06-01", "2026-06-30").status_code, 201)  # 22 days
        self.assertEqual(rules.balance(self.employee, 2026)["available"], 0)

    def test_sick_and_unpaid_leave_do_not_use_annual_leave(self):
        self.send("2026-06-08", "2026-06-12", "sick")
        self.send("2026-06-15", "2026-07-31", "unpaid")
        self.assertEqual(rules.balance(self.employee, 2026)["available"], 22)

    def test_a_request_over_new_year_uses_both_years(self):
        self.send("2026-12-28", "2027-01-05")  # Mon-Thu, then Fri, Mon, Tue
        self.assertEqual(rules.balance(self.employee, 2026)["pending"], 4)
        self.assertEqual(rules.balance(self.employee, 2027)["pending"], 3)

    def test_overlaps_are_refused_until_the_first_request_is_gone(self):
        first = self.send("2026-06-08", "2026-06-10").data["id"]
        self.refused(self.send("2026-06-10", "2026-06-11", "sick"), "start_date", "already covers")
        self.act(self.employee, first, "cancel")
        self.assertEqual(self.send("2026-06-10", "2026-06-11").status_code, 201)

    def test_preview_agrees_with_submit_and_saves_nothing(self):
        client = self.client_for(self.employee)
        query = {"leave_type": "annual", "start_date": "2026-06-05", "end_date": "2026-06-09"}
        data = client.get(f"{URL}/preview", query).data
        self.assertEqual(data["working_days"], 3)
        self.assertEqual(data["years"], [{"year": 2026, "days": 3, "remaining": 19}])
        bad = client.get(f"{URL}/preview", {**query, "end_date": "2026-06-04"}).data
        self.assertIn("end_date", bad["problems"])
        self.assertEqual(LeaveRequest.objects.count(), 0)


class DecisionTests(Base):
    def setUp(self):
        super().setUp()
        self.pk = self.send("2026-06-08", "2026-06-09", reason="Trip").data["id"]

    def test_employee_sees_who_decided_and_why(self):
        self.assertEqual(self.act(self.manager, self.pk, "reject", note="Release week").status_code, 200)
        data = self.client_for(self.employee).get(f"{URL}/{self.pk}").data
        self.assertEqual(data["status"], "rejected")
        self.assertEqual([e["action"] for e in data["history"]], ["submitted", "rejected"])
        self.assertEqual(data["history"][1]["actor"]["name"], "Mia")
        self.assertEqual(data["history"][1]["note"], "Release week")

    def test_rejecting_needs_a_reason_and_approving_does_not(self):
        self.assertEqual(self.act(self.manager, self.pk, "reject", note="   ").status_code, 400)
        self.assertEqual(LeaveRequest.objects.get().status, "pending")
        self.assertEqual(self.act(self.manager, self.pk, "approve").status_code, 200)

    def test_a_decision_is_final(self):
        self.act(self.manager, self.pk, "approve")
        second = self.act(self.manager, self.pk, "reject", note="Changed my mind")
        self.assertEqual(second.status_code, 409)
        self.assertIn("already approved by Mia", second.data["detail"])
        self.assertEqual(RequestEvent.objects.count(), 2)

    def test_cancelled_request_cannot_be_approved(self):
        self.act(self.employee, self.pk, "cancel")
        self.assertEqual(self.act(self.manager, self.pk, "approve").status_code, 409)

    def test_approved_leave_can_be_cancelled_only_before_it_starts(self):
        self.act(self.manager, self.pk, "approve")
        with patch("django.utils.timezone.localdate", return_value=date(2026, 6, 8)):
            self.assertEqual(self.act(self.employee, self.pk, "cancel").status_code, 409)
        self.assertEqual(self.act(self.employee, self.pk, "cancel").status_code, 200)
        self.assertEqual(rules.balance(self.employee, 2026)["available"], 22)

    def test_manager_sees_balance_and_who_else_is_away(self):
        self.send("2026-06-09", "2026-06-12", user=self.teammate)
        self.send("2026-06-09", "2026-06-12", user=self.outsider)
        data = self.client_for(self.manager).get(f"{URL}/{self.pk}").data
        self.assertEqual(data["balances"][0]["pending"], 2)
        self.assertEqual([item["name"] for item in data["team_away"]], ["Tom"])

    def test_decision_is_unread_until_the_employee_opens_it(self):
        def unread(user):
            return self.client_for(user).get(f"{URL}/{self.pk}").data["unread"]

        self.assertFalse(unread(self.employee))
        self.act(self.manager, self.pk, "approve")
        self.assertTrue(unread(self.employee))
        self.assertFalse(unread(self.manager))
        self.assertEqual(self.act(self.manager, self.pk, "read").status_code, 403)
        self.assertEqual(self.act(self.teammate, self.pk, "read").status_code, 404)
        self.assertTrue(unread(self.employee))
        self.assertEqual(self.act(self.employee, self.pk, "read").status_code, 204)
        self.assertFalse(unread(self.employee))

    def test_cancelling_clears_the_unread_marker(self):
        self.act(self.manager, self.pk, "approve")
        self.act(self.employee, self.pk, "cancel")
        self.assertFalse(LeaveRequest.objects.get().decision_unread)

    def test_queue_shows_the_longest_waiting_first(self):
        second = self.send("2026-07-06", "2026-07-06").data["id"]
        queue = self.client_for(self.manager).get(URL, {"status": "pending"}).data
        self.assertEqual([item["id"] for item in queue], [self.pk, second])


class DatabaseTests(Base):
    """The database refuses bad rows even if the Python checks are bypassed."""

    def insert(self, start, end, **extra):
        return LeaveRequest.objects.create(
            employee=self.employee, leave_type="annual", start_date=start, end_date=end,
            created_at=timezone.now(), **extra,
        )

    def test_constraints(self):
        item = self.insert(date(2026, 6, 8), date(2026, 6, 10))
        bad_rows = [
            lambda: self.insert(date(2026, 6, 10), date(2026, 6, 12)),
            lambda: self.insert(date(2026, 7, 10), date(2026, 7, 9)),
            lambda: RequestEvent.objects.create(
                request=item, actor=self.manager, action="rejected", created_at=timezone.now()
            ),
            lambda: User.objects.create_user("x@example.com", "x", name="X", role="employee"),
        ]
        for insert in bad_rows:
            with self.assertRaises(IntegrityError), transaction.atomic():
                insert()
        self.insert(date(2026, 6, 10), date(2026, 6, 12), status="rejected")

    def test_seed_is_repeatable(self):
        call_command("seed_demo", verbosity=0)
        before = (User.objects.count(), LeaveRequest.objects.count(), RequestEvent.objects.count())
        call_command("seed_demo", verbosity=0)
        after = (User.objects.count(), LeaveRequest.objects.count(), RequestEvent.objects.count())
        self.assertEqual(before, after)
        call_command("seed_demo", "--reset", verbosity=0)
        self.assertEqual(before[1], LeaveRequest.objects.count())


@fast_passwords
class SimultaneousTests(TransactionTestCase):
    """Real threads with their own database connections, released at the same moment."""

    def setUp(self):
        make_people(self)
        # A Monday next March, so both weeks used below fall in the same calendar year.
        march = date(timezone.localdate().year + 1, 3, 7)
        self.start = march - timedelta(days=march.weekday())

    def race(self, *actions):
        barrier, results = Barrier(len(actions)), []

        def run(action):
            try:
                barrier.wait()
                action()
                results.append("ok")
            except Exception as error:
                results.append(type(error).__name__)
            finally:
                connection.close()

        threads = [Thread(target=run, args=[action]) for action in actions]
        [thread.start() for thread in threads]
        [thread.join() for thread in threads]
        return sorted(results)

    def test_two_decisions(self):
        item = services.submit(self.employee, "annual", self.start, self.start)
        result = self.race(
            lambda: services.decide(item.pk, self.manager, "approved"),
            lambda: services.decide(item.pk, self.manager, "rejected", "No"),
        )
        self.assertEqual(result, ["Conflict", "ok"])
        self.assertEqual(RequestEvent.objects.count(), 2)

    def test_double_submit(self):
        submit = lambda: services.submit(self.employee, "annual", self.start, self.start)
        self.assertEqual(self.race(submit, submit), ["ValidationError", "ok"])
        self.assertEqual(LeaveRequest.objects.count(), 1)

    def test_balance_cannot_be_overspent(self):
        User.objects.filter(pk=self.employee.pk).update(annual_allowance=5)
        later = self.start + timedelta(weeks=1)
        result = self.race(
            lambda: services.submit(self.employee, "annual", self.start, self.start + timedelta(days=3)),
            lambda: services.submit(self.employee, "annual", later, later + timedelta(days=3)),
        )
        self.assertEqual(result, ["ValidationError", "ok"])
