from datetime import date, time, timedelta

from django.db import transaction
from django.utils import timezone
from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.permissions import HasBusiness
from apps.availability.models import monday_of
from apps.availability.serializers import parse_week
from apps.staff.views import PortalView

from .models import Schedule, Shift, ShiftTemplate
from .notify import notify_schedule_published, queue_rota_updates
from .serializers import CopyDaySerializer, GenerateSerializer, ShiftTemplateSerializer, ShiftWriteSerializer
from .services import ScheduleLocked, generate_schedule, rank_candidates, schedule_payload


class ShiftTemplateViewSet(viewsets.ModelViewSet):
    permission_classes = [HasBusiness]
    serializer_class = ShiftTemplateSerializer
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        return ShiftTemplate.objects.filter(business_id=self.request.user.business_id)

    def perform_create(self, serializer):
        serializer.save(business=self.request.user.business)

    @action(detail=False, methods=["post"], url_path="copy-day")
    @transaction.atomic
    def copy_day(self, request):
        """Make other days match one day — replaces whatever those days had."""
        s = CopyDaySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        qs = self.get_queryset()
        source = list(qs.filter(weekday=s.validated_data["from_weekday"]))
        targets = s.validated_data["to_weekdays"]
        qs.filter(weekday__in=targets).delete()
        ShiftTemplate.objects.bulk_create(
            ShiftTemplate(
                business=request.user.business, weekday=day, start_time=t.start_time, end_time=t.end_time, role=t.role, headcount=t.headcount
            )
            for day in targets
            for t in source
        )
        return Response(self.get_serializer(self.get_queryset(), many=True).data)


class ScheduleViewSet(viewsets.GenericViewSet):
    permission_classes = [HasBusiness]

    def get_queryset(self):
        return Schedule.objects.filter(business_id=self.request.user.business_id)

    def list(self, request):
        """The rota for ?week= (default: next week). `schedule` is null until one is generated."""
        business = request.user.business
        week = parse_week(request.query_params.get("week"), monday_of(business.today()) + timedelta(weeks=1))
        schedule = self.get_queryset().filter(week_start_date=week).first()
        return Response(
            {
                "week_start": week,
                "has_templates": business.shift_templates.exists(),
                "schedule": schedule_payload(schedule) if schedule else None,
            }
        )

    @action(detail=False, methods=["post"])
    def generate(self, request):
        s = GenerateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        business = request.user.business
        week = monday_of(s.validated_data["week_start"])
        if week < monday_of(business.today()):
            raise ValidationError({"week_start": "That week has already passed."})
        if not business.shift_templates.exists():
            raise ValidationError({"detail": "Set up your shifts first so we know who you need when."})
        try:
            schedule = generate_schedule(business, week)
        except ScheduleLocked as e:
            return Response({"detail": str(e)}, status=status.HTTP_409_CONFLICT)
        return Response(schedule_payload(schedule))

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        schedule = self.get_object()
        notified = 0
        if schedule.status != Schedule.Status.PUBLISHED:
            with transaction.atomic():
                schedule.publish()
                notified = notify_schedule_published(schedule)
        return Response({**schedule_payload(schedule), "notified": notified})

    @action(detail=True, methods=["get"])
    def candidates(self, request, pk=None):
        """Who could work ?date=&start=&end=&role= — best first, with reasons. ?exclude=<shift id> when editing."""
        schedule = self.get_object()
        p = request.query_params
        try:
            day, start, end = date.fromisoformat(p["date"]), time.fromisoformat(p["start"]), time.fromisoformat(p["end"])
            exclude = int(p["exclude"]) if p.get("exclude") else None
        except (KeyError, ValueError):
            raise ValidationError({"detail": "date, start and end are required (YYYY-MM-DD, HH:MM)."})
        role = " ".join(p.get("role", "").split()).lower()
        return Response(rank_candidates(schedule, day, start, end, role, exclude))


class ShiftViewSet(mixins.CreateModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """Manual overrides. Every change returns the whole rota so warnings and costs stay in sync."""

    permission_classes = [HasBusiness]
    serializer_class = ShiftWriteSerializer
    http_method_names = ["post", "patch", "delete"]

    def get_queryset(self):
        return Shift.objects.filter(schedule__business_id=self.request.user.business_id).select_related("schedule")

    # Edits to a published rota queue a (batched) text to whoever is affected.

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        shift = s.save()
        queue_rota_updates(shift.schedule, [shift.staff_id])
        return Response(schedule_payload(shift.schedule), status=status.HTTP_201_CREATED)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        shift = self.get_object()
        before = shift.staff_id
        s = self.get_serializer(shift, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        shift = s.save()
        queue_rota_updates(shift.schedule, [before, shift.staff_id])
        from apps.callout.services import resolve_if_filled

        resolve_if_filled(shift)  # owner covered a sick call by hand
        return Response(schedule_payload(shift.schedule))

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        shift = self.get_object()
        schedule, staff_id = shift.schedule, shift.staff_id
        shift.delete()
        queue_rota_updates(schedule, [staff_id])
        return Response(schedule_payload(schedule))


class PortalShiftsView(PortalView):
    """A staff member's upcoming shifts from published rotas."""

    def get(self, request, token):
        from apps.callout.services import shift_start

        now = timezone.now()
        shifts = Shift.objects.filter(
            staff=self.staff, schedule__status=Schedule.Status.PUBLISHED, date__gte=self.staff.business.today()
        ).select_related("schedule__business")[:30]
        return Response(
            [
                {
                    "id": sh.id,
                    "date": sh.date,
                    "start_time": sh.start_time.strftime("%H:%M"),
                    "end_time": sh.end_time.strftime("%H:%M"),
                    "role": sh.role_required,
                    "can_call_out": shift_start(sh) > now,
                }
                for sh in shifts
            ]
        )
