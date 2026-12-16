from django.contrib.auth import authenticate, login, logout
from django.db import connection
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from . import rules, services
from .auth import CookieSessionAuthentication, IsEmployee, IsManager, LoginThrottle
from .models import LeaveRequest, User
from .serializers import (
    DatesInput, DecisionInput, LeaveRequestSerializer, LoginInput, MeSerializer, StatusFilter,
    SubmitInput,
)


def _valid(serializer_class, data):
    serializer = serializer_class(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def _visible_to(user):
    """The access rule for every request endpoint. Employees reach their own requests,
    managers reach those of their direct reports, and anything else does not exist."""
    requests = LeaveRequest.objects.select_related("employee").prefetch_related("history__actor")
    if user.role == User.Role.MANAGER:
        return requests.filter(employee__manager=user)
    return requests.filter(employee=user)


def _show(user, pk):
    leave_request = get_object_or_404(_visible_to(user), pk=pk)
    data = LeaveRequestSerializer(leave_request, context={"user": user}).data
    if user.role == User.Role.MANAGER:
        data.update(_decision_context(leave_request))
    return Response(data)


def _decision_context(leave_request):
    """What a manager needs in order to decide: balance, and who else on the team is away."""
    start, end = leave_request.start_date, leave_request.end_date
    others = (
        LeaveRequest.objects.select_related("employee")
        .filter(
            employee__manager=leave_request.employee.manager_id,
            status__in=LeaveRequest.ACTIVE,
            start_date__lte=end,
            end_date__gte=start,
        )
        .exclude(employee=leave_request.employee)
        .order_by("start_date", "id")
    )
    return {
        "balances": [
            rules.balance(leave_request.employee, year) for year in range(start.year, end.year + 1)
        ],
        "team_away": [
            {
                "id": item.pk,
                "name": item.employee.name,
                "start_date": item.start_date,
                "end_date": item.end_date,
                "status": item.status,
            }
            for item in others
        ],
    }


# Session -------------------------------------------------------------------------------


def _session(user):
    return Response({"user": MeSerializer(user).data if user.is_authenticated else None})


@api_view(["GET"])
@permission_classes([AllowAny])
def session_view(request):
    get_token(request)  # sets the CSRF cookie the frontend sends back on every change
    return _session(request.user)


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([LoginThrottle])
def login_view(request):
    # DRF only checks CSRF for signed-in users, so sign-in has to ask for it.
    CookieSessionAuthentication().enforce_csrf(request)
    data = _valid(LoginInput, request.data)
    user = authenticate(request, username=data["email"].lower(), password=data["password"])
    if user is None:
        # The same answer for both cases, so nobody can find out which emails exist.
        raise ValidationError({"detail": ["That email and password do not match."]})
    login(request._request, user)
    return _session(user)


@api_view(["POST"])
def logout_view(request):
    logout(request._request)
    return Response(status=204)


# Leave ---------------------------------------------------------------------------------


@api_view(["GET"])
@permission_classes([IsEmployee])
def balance_view(request):
    year = timezone.localdate().year
    return Response([rules.balance(request.user, y) for y in (year, year + 1)])


@api_view(["GET"])
@permission_classes([IsEmployee])
def preview_view(request):
    """Runs the real checks without saving, so the form can show the effect of the dates."""
    data = _valid(DatesInput, request.query_params)
    problems = rules.find_problems(
        request.user, data["leave_type"], data["start_date"], data["end_date"]
    )
    if problems:
        return Response({"problems": problems, "working_days": None, "years": []})
    years = []
    if data["leave_type"] == LeaveRequest.Type.ANNUAL:
        for year, days in rules.working_days_by_year(data["start_date"], data["end_date"]).items():
            available = rules.balance(request.user, year)["available"]
            years.append({"year": year, "days": days, "remaining": available - days})
    return Response({
        "problems": {},
        "working_days": rules.working_days(data["start_date"], data["end_date"]),
        "years": years,
    })


@api_view(["GET", "POST"])
def requests_view(request):
    if request.method == "POST":
        if not IsEmployee().has_permission(request, None):
            return Response({"detail": IsEmployee.message}, status=403)
        created = services.submit(request.user, **_valid(SubmitInput, request.data))
        response = _show(request.user, created.pk)
        response.status_code = 201
        return response

    status = _valid(StatusFilter, request.query_params).get("status")
    found = _visible_to(request.user)
    if status:
        found = found.filter(status=status)
    if request.user.role == User.Role.MANAGER and status == LeaveRequest.Status.PENDING:
        found = found.order_by("created_at", "id")  # whoever has waited longest comes first
    return Response(LeaveRequestSerializer(found, many=True, context={"user": request.user}).data)


@api_view(["GET"])
def request_view(request, pk):
    return _show(request.user, pk)


def _decide(request, pk, status):
    get_object_or_404(_visible_to(request.user), pk=pk)
    services.decide(pk, request.user, status, _valid(DecisionInput, request.data)["note"])
    return _show(request.user, pk)


@api_view(["POST"])
@permission_classes([IsManager])
def approve_view(request, pk):
    return _decide(request, pk, LeaveRequest.Status.APPROVED)


@api_view(["POST"])
@permission_classes([IsManager])
def reject_view(request, pk):
    return _decide(request, pk, LeaveRequest.Status.REJECTED)


@api_view(["POST"])
@permission_classes([IsEmployee])
def cancel_view(request, pk):
    get_object_or_404(_visible_to(request.user), pk=pk)
    services.cancel(pk, request.user)
    return _show(request.user, pk)


@api_view(["POST"])
@permission_classes([IsEmployee])
def read_view(request, pk):
    """A separate call, because loading a page (GET) should never change data."""
    get_object_or_404(_visible_to(request.user), pk=pk)
    LeaveRequest.objects.filter(pk=pk).update(decision_unread=False)
    return Response(status=204)


@api_view(["GET"])
@permission_classes([AllowAny])
def health_view(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return Response({"status": "ok"})
