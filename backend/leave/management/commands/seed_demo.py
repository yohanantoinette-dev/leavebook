from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from leave.models import LeaveRequest, RequestEvent, User

# Synthetic accounts for reviewers. Not for use outside a demo.
PASSWORD = "Demo-leave-2026"
MANAGERS = [("priya.nair@example.com", "Priya Nair"), ("daniel.reyes@example.com", "Daniel Reyes")]
EMPLOYEES = [
    ("amelia.hart@example.com", "Amelia Hart", "priya.nair@example.com"),
    ("ben.okoro@example.com", "Ben Okoro", "priya.nair@example.com"),
    ("chloe.martin@example.com", "Chloe Martin", "daniel.reyes@example.com"),
]


class Command(BaseCommand):
    help = "Create demo accounts and sample requests. Does nothing if they already exist."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset", action="store_true",
            help="Delete the demo accounts and ALL their requests first, then create them again.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        emails = [row[0] for row in MANAGERS + EMPLOYEES]
        if options["reset"]:
            LeaveRequest.objects.filter(employee__email__in=emails).delete()
            User.objects.filter(email__in=[row[0] for row in EMPLOYEES]).delete()
            User.objects.filter(email__in=[row[0] for row in MANAGERS]).delete()
        elif User.objects.filter(email__in=emails).exists():
            self.stdout.write("Demo data already present, nothing changed.")
            return

        people = {}
        for email, name in MANAGERS:
            people[email] = User.objects.create_user(
                email, PASSWORD, name=name, role=User.Role.MANAGER
            )
        for email, name, manager in EMPLOYEES:
            people[email] = User.objects.create_user(
                email, PASSWORD, name=name, role=User.Role.EMPLOYEE, manager=people[manager]
            )
        self._sample_requests(people)
        self.stdout.write(self.style.SUCCESS("Demo data created."))

    def _sample_requests(self, people):
        """Dates are relative to today, so the samples make sense whenever this runs."""
        amelia = people["amelia.hart@example.com"]
        ben = people["ben.okoro@example.com"]
        chloe = people["chloe.martin@example.com"]
        today = timezone.localdate()
        monday = today + timedelta(days=7 - today.weekday())

        def add(employee, kind, week, first, last, reason, age, outcome=None, note=""):
            """week = weeks after next Monday; first/last = weekday numbers, 0 is Monday."""
            start = monday + timedelta(weeks=week, days=first)
            end = monday + timedelta(weeks=week, days=last)
            sent = timezone.now() - timedelta(days=age)
            item = LeaveRequest.objects.create(
                employee=employee, leave_type=kind, start_date=start, end_date=end,
                reason=reason, status=outcome or "pending", created_at=sent,
                decision_unread=outcome == "rejected",
            )
            RequestEvent.objects.create(
                request=item, actor=employee, action="submitted", created_at=sent
            )
            if outcome:
                RequestEvent.objects.create(
                    request=item, actor=employee.manager, action=outcome, note=note,
                    created_at=sent + timedelta(hours=20),
                )

        add(amelia, "annual", 4, 0, 4, "Family visit", 12, "approved", "Enjoy the break.")
        add(amelia, "annual", 2, 3, 4, "Long weekend", 9, "rejected",
            "The quarterly release is that week. Any week after it is fine.")
        add(amelia, "unpaid", 8, 0, 1, "Moving house", 2)
        add(ben, "annual", 4, 2, 7, "Hiking trip", 3)
        add(ben, "sick", -2, 1, 2, "", 8, "approved")
        add(chloe, "annual", 3, 0, 2, "Wedding", 1)
