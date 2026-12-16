from rest_framework import serializers

from .models import LeaveRequest, RequestEvent, User
from .rules import can_cancel, working_days


class PersonSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "name"]


class MeSerializer(serializers.ModelSerializer):
    manager = PersonSerializer()

    class Meta:
        model = User
        fields = ["id", "name", "email", "role", "manager"]


class EventSerializer(serializers.ModelSerializer):
    actor = PersonSerializer()

    class Meta:
        model = RequestEvent
        fields = ["id", "action", "actor", "note", "created_at"]


class LeaveRequestSerializer(serializers.ModelSerializer):
    """What the screens receive. The can_* flags tell them which buttons to show, so the
    rules are not written a second time in the frontend."""

    employee = PersonSerializer()
    history = EventSerializer(many=True)
    working_days = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()
    can_decide = serializers.SerializerMethodField()
    unread = serializers.SerializerMethodField()

    class Meta:
        model = LeaveRequest
        fields = [
            "id", "employee", "leave_type", "start_date", "end_date", "working_days",
            "reason", "status", "created_at", "history", "can_cancel", "can_decide",
            "unread",
        ]

    def get_working_days(self, obj):
        return working_days(obj.start_date, obj.end_date)

    def get_can_cancel(self, obj):
        return self.context["user"].pk == obj.employee_id and can_cancel(obj)

    def get_can_decide(self, obj):
        return (
            self.context["user"].pk == obj.employee.manager_id
            and obj.status == LeaveRequest.Status.PENDING
        )

    def get_unread(self, obj):
        return self.context["user"].pk == obj.employee_id and obj.decision_unread


class LoginInput(serializers.Serializer):
    email = serializers.CharField(max_length=254)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class DatesInput(serializers.Serializer):
    leave_type = serializers.ChoiceField(choices=LeaveRequest.Type.choices)
    start_date = serializers.DateField()
    end_date = serializers.DateField()


class SubmitInput(DatesInput):
    reason = serializers.CharField(max_length=500, allow_blank=True, default="")


class DecisionInput(serializers.Serializer):
    note = serializers.CharField(max_length=500, allow_blank=True, default="")


class StatusFilter(serializers.Serializer):
    status = serializers.ChoiceField(choices=LeaveRequest.Status.choices, required=False)
