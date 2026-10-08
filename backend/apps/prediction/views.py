from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Max
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasBusiness
from apps.availability.models import monday_of
from apps.availability.serializers import parse_week
from apps.billing.permissions import require_feature
from apps.billing.plans import PREDICTION, has

from .csv_import import CsvImportError
from .ml import MIN_DAYS_FOR_MODEL
from .models import DemandData, DemandModel
from .services import forecast_week, import_csv, recommendations
from .tasks import train_demand_model


def status_payload(business) -> dict:
    agg = DemandData.objects.filter(business=business, actual_demand__isnull=False).aggregate(
        days=Count("date", distinct=True), last=Max("date")
    )
    dm = DemandModel.objects.filter(business=business).first()
    return {
        "has_data": bool(agg["days"]),
        "locked": not has(business, PREDICTION),
        "days_of_data": agg["days"],
        "last_date": agg["last"],
        "first_date": dm.first_date if dm else None,
        "min_days_for_model": MIN_DAYS_FOR_MODEL,
        "method": dm.method if dm else None,
        "mae_pct": dm.mae_pct if dm else None,
        "trained_at": dm.trained_at if dm else None,
        # Data newer than the model → a (re)train is queued or running.
        "training": bool(agg["days"]) and (dm is None or dm.last_date != agg["last"] or dm.days_of_data != agg["days"]),
    }


class DemandStatusView(APIView):
    permission_classes = [HasBusiness]

    def get(self, request):
        return Response(status_payload(request.user.business))

    def delete(self, request):
        """Start again: remove all sales data and the model."""
        business = request.user.business
        DemandData.objects.filter(business=business).delete()
        DemandModel.objects.filter(business=business).delete()
        return Response(status_payload(business))


class DemandUploadView(APIView):
    permission_classes = [HasBusiness]
    parser_classes = [MultiPartParser]
    throttle_scope = "upload"

    def post(self, request):
        business = request.user.business
        require_feature(business, PREDICTION, "Busy-time predictions")
        upload = request.FILES.get("file")
        if upload is None:
            return Response({"detail": "Choose a CSV file to upload."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            result = import_csv(business, upload.read())
        except CsvImportError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        transaction.on_commit(lambda: train_demand_model.delay(business.id))
        hours = sorted(result.hourly)
        return Response(
            {
                "rows_read": result.rows_read,
                "rows_skipped": result.rows_skipped,
                "errors": result.errors,
                "hours_imported": len(hours),
                "from_date": hours[0][0],
                "to_date": hours[-1][0],
                "status": status_payload(business),
            }
        )


class DemandWeekView(APIView):
    """Predicted demand per hour for ?week=, plus staffing recommendations."""

    permission_classes = [HasBusiness]

    def get(self, request):
        business = request.user.business
        week = parse_week(request.query_params.get("week"), monday_of(business.today()) + timedelta(weeks=1))
        locked = not has(business, PREDICTION)
        f, preds = (None, {}) if locked else forecast_week(business, week)
        if f is None:
            return Response({"week_start": week, "enabled": False, "locked": locked, "method": None, "hours": [], "recommendations": []})
        return Response(
            {
                "week_start": week,
                "enabled": True,
                "locked": False,
                "method": f.method,
                "hours": [
                    {"date": d, "hour": h, "demand": round(v, 1), "level": round(f.level(v), 2)} for (d, h), v in sorted(preds.items())
                ],
                "recommendations": recommendations(business, week, preds),
            }
        )
