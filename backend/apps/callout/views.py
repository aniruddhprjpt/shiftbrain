from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import HasBusiness
from apps.scheduling.models import Schedule, Shift
from apps.staff.models import StaffMember
from apps.staff.views import PortalView

from .models import Callout, CalloutRequest
from .services import CalloutError, assign_by_owner, respond, shift_start, start_callout


def _person(s):
    return {"id": s.id, "name": s.name} if s else None


def _shift(sh: Shift) -> dict:
    return {
        "id": sh.id,
        "date": sh.date,
        "start_time": sh.start_time.strftime("%H:%M"),
        "end_time": sh.end_time.strftime("%H:%M"),
        "role": sh.role_required,
        "week_start": sh.schedule.week_start_date,
    }


def callout_payload(c: Callout) -> dict:
    staff_by_id = {s.id: s for s in StaffMember.objects.filter(id__in=c.options)}
    return {
        "id": c.id,
        "status": c.status,
        "reason": c.reason,
        "via": c.via,
        "created_at": c.created_at,
        "escalated_at": c.escalated_at,
        "resolved_at": c.resolved_at,
        "shift": _shift(c.shift),
        "staff": _person(c.staff),
        "replacement": _person(c.replacement),
        "requests": [
            {"staff_id": r.staff_id, "name": r.staff.name, "response": r.response, "sent_at": r.sent_at} for r in c.requests.all()
        ],
        "options": [_person(staff_by_id[i]) for i in c.options if i in staff_by_id],
    }


# ---------- Owner ----------


class CalloutViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Active callouts (plus anything resolved in the last 2 days, so the owner sees what happened)."""

    permission_classes = [HasBusiness]

    def get_queryset(self):
        return (
            Callout.objects.filter(shift__schedule__business_id=self.request.user.business_id)
            .select_related("shift__schedule", "staff", "replacement")
            .prefetch_related("requests__staff")
        )

    def list(self, request):
        recent = timezone.now() - timezone.timedelta(days=2)
        qs = self.get_queryset().filter(shift__date__gte=timezone.now().date() - timezone.timedelta(days=1))
        qs = [c for c in qs if c.is_active or (c.resolved_at and c.resolved_at >= recent)]
        return Response([callout_payload(c) for c in qs])

    class AssignSerializer(serializers.Serializer):
        staff = serializers.IntegerField()

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        callout = get_object_or_404(self.get_queryset(), pk=pk)
        s = self.AssignSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        staff = get_object_or_404(StaffMember, pk=s.validated_data["staff"], business_id=request.user.business_id, is_active=True)
        try:
            assign_by_owner(callout.id, staff)
        except CalloutError as e:
            return Response({"detail": str(e)}, status=status.HTTP_409_CONFLICT)
        return Response(callout_payload(self.get_queryset().get(pk=pk)))


# ---------- Staff (magic link) ----------


class PortalCalloutView(PortalView):
    """"I can't make this shift." """

    class InputSerializer(serializers.Serializer):
        shift = serializers.IntegerField()
        reason = serializers.CharField(required=False, allow_blank=True, max_length=200, default="")

    def post(self, request, token):
        s = self.InputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        shift = Shift.objects.filter(pk=s.validated_data["shift"], staff=self.staff).select_related("schedule__business").first()
        if shift is None:
            return Response({"detail": "That isn't one of your shifts."}, status=status.HTTP_404_NOT_FOUND)
        try:
            callout = start_callout(shift, self.staff, s.validated_data["reason"])
        except CalloutError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"id": callout.id, "status": callout.status, "shift": _shift(callout.shift)}, status=status.HTTP_201_CREATED)


class PortalCoverRequestsView(PortalView):
    """Cover requests waiting for this person's answer."""

    def get(self, request, token):
        now = timezone.now()
        reqs = CalloutRequest.objects.filter(
            staff=self.staff, response=CalloutRequest.Response.PENDING, callout__status__in=Callout.ACTIVE, callout__shift__staff__isnull=True
        ).select_related("callout__shift__schedule__business")
        return Response([{"id": r.id, "shift": _shift(r.callout.shift)} for r in reqs if shift_start(r.callout.shift) > now])


class PortalCoverAnswerView(PortalView):
    class InputSerializer(serializers.Serializer):
        answer = serializers.ChoiceField(choices=["yes", "no"])

    def post(self, request, token, pk):
        if not CalloutRequest.objects.filter(pk=pk, staff=self.staff).exists():
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        s = self.InputSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        outcome, message = respond(pk, s.validated_data["answer"] == "yes")
        return Response({"outcome": outcome, "message": message})
