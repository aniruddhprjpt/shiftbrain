from datetime import timedelta

from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasBusiness
from apps.staff.models import StaffMember
from apps.staff.views import PortalView

from .models import SUBMIT_WEEKS_AHEAD, Availability, TimeOffRequest, monday_of, week_availability
from .serializers import AvailabilitySubmitSerializer, TimeOffSerializer, parse_week


def _upcoming_time_off(qs, today):
    return qs.filter(end_date__gte=today).select_related("staff")


class StaffWeekMixin:
    """GET/PUT one staff member's availability (`self.staff`). Shared by the magic link and the owner."""

    def get(self, request, **kwargs):
        staff = self.staff
        this_monday = monday_of(staff.business.today())
        week = parse_week(request.query_params.get("week"), this_monday + timedelta(weeks=1))
        eff = week_availability([staff], week)[staff.id]
        pattern = Availability.objects.filter(staff=staff, recurring=True).first()
        return Response(
            {
                "week_start": week,
                "weeks": [this_monday + timedelta(weeks=i) for i in range(SUBMIT_WEEKS_AHEAD + 1)],
                "source": eff.source,
                "days": eff.days,
                "notes": eff.notes,
                "submitted_at": eff.submitted_at,
                "pattern": pattern.days if pattern else None,
                "pattern_notes": pattern.notes if pattern else "",
            }
        )

    def put(self, request, **kwargs):
        serializer = AvailabilitySubmitSerializer(data=request.data, context={"staff": self.staff})
        serializer.is_valid(raise_exception=True)
        row = serializer.save()
        return Response({"week_start": row.week_start_date, "recurring": row.recurring, "submitted_at": row.submitted_at})


# ---------- Staff (magic link) ----------


class PortalAvailabilityView(StaffWeekMixin, PortalView):
    pass


class PortalTimeOffView(PortalView):
    def get(self, request, token):
        qs = _upcoming_time_off(self.staff.time_off_requests.all(), self.staff.business.today())
        return Response(TimeOffSerializer(qs, many=True).data)

    def post(self, request, token):
        serializer = TimeOffSerializer(data=request.data, context={"staff": self.staff})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class PortalTimeOffDetailView(PortalView):
    def delete(self, request, token, pk):
        req = self.staff.time_off_requests.filter(pk=pk).first()
        if req is None:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        if req.status != TimeOffRequest.Status.PENDING:
            return Response(
                {"detail": "Your manager has already answered this one. Ask them if you need to change it."},
                status=status.HTTP_409_CONFLICT,
            )
        req.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ---------- Owner ----------


class OwnerStaffAvailabilityView(StaffWeekMixin, APIView):
    """Owner edits a staff member's availability, e.g. after a "can't do Monday" text."""

    permission_classes = [HasBusiness]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.staff = get_object_or_404(
            StaffMember.objects.select_related("business"),
            pk=kwargs["staff_id"],
            business_id=request.user.business_id,
            is_active=True,
        )


class AvailabilityOverviewView(APIView):
    """Everyone's availability for one week, for the owner's grid."""

    permission_classes = [HasBusiness]

    def get(self, request):
        business = request.user.business
        week = parse_week(request.query_params.get("week"), monday_of(business.today()) + timedelta(weeks=1))
        staff = list(StaffMember.objects.filter(business=business, is_active=True))
        weeks = week_availability(staff, week)
        return Response(
            {
                "week_start": week,
                "staff": [
                    {
                        "id": s.id,
                        "name": s.name,
                        "role_tags": s.role_tags,
                        "magic_link": s.magic_link,
                        "source": weeks[s.id].source,
                        "days": weeks[s.id].days,
                        "notes": weeks[s.id].notes,
                        "submitted_at": weeks[s.id].submitted_at,
                    }
                    for s in staff
                ],
            }
        )


class TimeOffViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Owner: upcoming time-off requests (optionally ?status=pending), approve/decline."""

    permission_classes = [HasBusiness]
    serializer_class = TimeOffSerializer

    def get_queryset(self):
        business = self.request.user.business
        qs = TimeOffRequest.objects.filter(staff__business=business, staff__is_active=True)
        if self.action == "list":
            qs = _upcoming_time_off(qs, business.today())
            if self.request.query_params.get("status") in TimeOffRequest.Status.values:
                qs = qs.filter(status=self.request.query_params["status"])
        return qs

    def _decide(self, approve: bool):
        req = self.get_object()
        req.decide(approve, self.request.user)
        return Response(self.get_serializer(req).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._decide(True)

    @action(detail=True, methods=["post"])
    def decline(self, request, pk=None):
        return self._decide(False)
