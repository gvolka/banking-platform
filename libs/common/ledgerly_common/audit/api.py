"""Building blocks for admin endpoints, so that acting without leaving a trace is hard."""

from django.db import transaction
from django.urls import path
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.generics import ListAPIView
from rest_framework.pagination import CursorPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from ledgerly_common.audit.models import AuditEntry
from ledgerly_common.user_auth import IsAdmin


def record(request, action, target_id, reason, **details):
    AuditEntry.objects.create(
        actor_id=request.user.id,
        action=action,
        target_id=str(target_id),
        reason=reason,
        details=details,
        ip_address=request.headers.get("X-Forwarded-For", "").split(",")[-1].strip() or None,
    )


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=5, max_length=300)


class AdminAction(APIView):
    """A POST that changes something as an admin. A subclass sets `action` and writes `act`.

    The reason is compulsory, and the change and its audit entry are saved together: if one
    can't be, neither is.
    """

    permission_classes = [IsAdmin]
    action = ""
    result_serializer = None

    def act(self, target_id, reason):
        """Make the change. Return the changed object."""
        raise NotImplementedError

    @extend_schema(request=ReasonSerializer)
    def post(self, request, pk):
        body = ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        reason = body.validated_data["reason"]
        with transaction.atomic():
            result = self.act(pk, reason)
            record(request, self.action, pk, reason)
        return Response(self.result_serializer(result).data)


class AuditEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditEntry
        fields = ["id", "actor_id", "action", "target_id", "reason", "details", "ip_address", "at"]


class NewestFirst(CursorPagination):
    page_size = 50
    ordering = "-id"


class AuditLogView(ListAPIView):
    permission_classes = [IsAdmin]
    serializer_class = AuditEntrySerializer
    pagination_class = NewestFirst

    def get_queryset(self):
        entries = AuditEntry.objects.all()
        if target := self.request.query_params.get("target_id"):
            entries = entries.filter(target_id=target)
        return entries


urlpatterns = [path("admin/audit", AuditLogView.as_view())]
