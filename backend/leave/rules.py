"""The leave rules. Every screen and endpoint gets its answers from here."""

from datetime import date, timedelta

from django.utils import timezone

from .models import LeaveRequest

SICK_LOOKBACK_DAYS = 30


def working_days_by_year(start, end):
    """Monday to Friday, both ends included, e.g. {2026: 3, 2027: 1}."""
    days = {year: 0 for year in range(start.year, end.year + 1)}
    day = start
    while day <= end:
        if day.weekday() < 5:
            days[day.year] += 1
        day += timedelta(days=1)
    return days


def working_days(start, end):
    return sum(working_days_by_year(start, end).values())


def balance(employee, year):
    """Annual leave for one calendar year. Pending requests reserve their days."""
    used = {LeaveRequest.Status.APPROVED: 0, LeaveRequest.Status.PENDING: 0}
    requests = employee.leave_requests.filter(
        leave_type=LeaveRequest.Type.ANNUAL,
        status__in=LeaveRequest.ACTIVE,
        start_date__lte=date(year, 12, 31),
        end_date__gte=date(year, 1, 1),
    )
    for item in requests:
        used[item.status] += working_days_by_year(item.start_date, item.end_date)[year]
    approved, pending = used[LeaveRequest.Status.APPROVED], used[LeaveRequest.Status.PENDING]
    return {
        "year": year,
        "allowance": employee.annual_allowance,
        "approved": approved,
        "pending": pending,
        "available": employee.annual_allowance - approved - pending,
    }


def find_problems(employee, leave_type, start, end):
    """Reasons this request cannot be sent, as {field: message}. Empty means it is fine."""
    today = timezone.localdate()
    if end < start:
        return {"end_date": "The last day must be on or after the first day."}
    last_allowed = date(today.year + 1, 12, 31)
    if end > last_allowed:
        return {"end_date": f"You can request leave up to {_show(last_allowed)}."}

    if leave_type == LeaveRequest.Type.SICK:
        earliest = today - timedelta(days=SICK_LOOKBACK_DAYS)
        if start < earliest:
            return {
                "start_date": f"Sick leave can start up to {SICK_LOOKBACK_DAYS} days ago "
                f"({_show(earliest)}). Speak to your manager about earlier dates."
            }
    elif start < today:
        return {"start_date": "Only sick leave can start in the past."}

    per_year = working_days_by_year(start, end)
    if not sum(per_year.values()):
        return {"start_date": "These dates are all on a weekend, so no leave is needed."}

    clash = employee.leave_requests.filter(
        status__in=LeaveRequest.ACTIVE, start_date__lte=end, end_date__gte=start
    ).first()
    if clash:
        return {
            "start_date": f"Your {clash.status} request for {_show(clash.start_date)} to "
            f"{_show(clash.end_date)} already covers some of these days. "
            "Choose other dates or cancel that request first."
        }

    if leave_type == LeaveRequest.Type.ANNUAL:
        for year, days in per_year.items():
            available = balance(employee, year)["available"]
            if days > available:
                return {
                    "end_date": f"This uses {_count(days)} of your {year} annual leave "
                    f"and you have {available} available."
                }
    return {}


def can_cancel(leave_request):
    if leave_request.status == LeaveRequest.Status.PENDING:
        return True
    return (
        leave_request.status == LeaveRequest.Status.APPROVED
        and leave_request.start_date > timezone.localdate()
    )


def _show(day):
    return f"{day.day} {day:%b %Y}"


def _count(days):
    return f"{days} day" if days == 1 else f"{days} days"
