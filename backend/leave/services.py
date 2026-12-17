"""Everything that changes a leave request. Each function is one database transaction."""

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from .models import LeaveRequest, RequestEvent, User
from .rules import can_cancel, find_problems


class Conflict(APIException):
    status_code = 409
    default_code = "conflict"


def _record(leave_request, actor, action, note="", at=None):
    return RequestEvent.objects.create(
        request=leave_request, actor=actor, action=action, note=note, created_at=at or timezone.now()
    )


@transaction.atomic
def submit(employee, leave_type, start_date, end_date, reason=""):
    # Lock the employee's row so two simultaneous requests are checked one after the other.
    # Otherwise both could see the same free days and both be accepted.
    employee = User.objects.select_for_update().get(pk=employee.pk)
    problems = find_problems(employee, leave_type, start_date, end_date)
    if problems:
        raise ValidationError({field: [message] for field, message in problems.items()})
    now = timezone.now()
    leave_request = LeaveRequest.objects.create(
        employee=employee,
        leave_type=leave_type,
        start_date=start_date,
        end_date=end_date,
        reason=reason,
        created_at=now,
    )
    _record(leave_request, employee, RequestEvent.Action.SUBMITTED, at=now)
    return leave_request


@transaction.atomic
def decide(pk, manager, status, note=""):
    leave_request = LeaveRequest.objects.select_for_update().get(pk=pk)
    if leave_request.status != LeaveRequest.Status.PENDING:
        raise Conflict(_already(leave_request))
    if status == LeaveRequest.Status.REJECTED and not note:
        raise ValidationError({"note": ["Give a reason so the employee knows why."]})
    leave_request.status = status
    leave_request.decision_unread = True
    leave_request.save(update_fields=["status", "decision_unread"])
    _record(leave_request, manager, status, note)
    return leave_request


@transaction.atomic
def cancel(pk, employee):
    leave_request = LeaveRequest.objects.select_for_update().get(pk=pk)
    if not can_cancel(leave_request):
        if leave_request.status == LeaveRequest.Status.APPROVED:
            raise Conflict("This leave has already started, so it can no longer be cancelled here.")
        raise Conflict(_already(leave_request))
    leave_request.status = LeaveRequest.Status.CANCELLED
    leave_request.decision_unread = False
    leave_request.save(update_fields=["status", "decision_unread"])
    _record(leave_request, employee, RequestEvent.Action.CANCELLED)
    return leave_request


def _already(leave_request):
    last = leave_request.history.select_related("actor").last()
    return f"This request was already {leave_request.status} by {last.actor.name}. Nothing was changed."
