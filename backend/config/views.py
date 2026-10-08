import hmac
import logging
from datetime import timedelta

from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.utils import timezone
from django.views import defaults
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

logger = logging.getLogger(__name__)
RETRAINS_PER_TICK = 2  # keep each tick short; the rest catch up on the next ones


@csrf_exempt
@require_POST
def cron_tick(request):
    """The scheduler for hosts without a Celery beat process (e.g. Render's free plan).

    An external cron (cron-job.org) POSTs here every minute with `Authorization: Bearer <CRON_SECRET>`.
    Every job is idempotent, so a late, missed or doubled tick is harmless.
    """
    secret = settings.CRON_SECRET
    given = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
    if not secret:
        return JsonResponse({"detail": "Not found."}, status=404)
    if not hmac.compare_digest(given, secret):
        return JsonResponse({"detail": "Forbidden."}, status=403)

    from apps.accounts.models import Business
    from apps.callout.services import sweep
    from apps.prediction.models import DemandData
    from apps.prediction.tasks import train_demand_model
    from apps.scheduling.tasks import send_shift_reminders

    done = {}
    for name, job in (("sick_cover", sweep), ("reminders", send_shift_reminders)):
        try:
            result = job()
            done[name] = result if isinstance(result, int) else "ok"
        except Exception:  # one failing job mustn't stop the others
            logger.exception("cron job %s failed", name)
            done[name] = "error"

    # Weekly retrain, spread across ticks: businesses with sales data whose model is missing or a week old.
    stale = timezone.now() - timedelta(days=7)
    due = (
        Business.objects.filter(id__in=DemandData.objects.filter(actual_demand__isnull=False).values("business_id"))
        .exclude(demand_model__trained_at__gte=stale)
        .values_list("id", flat=True)[:RETRAINS_PER_TICK]
    )
    for business_id in due:
        try:
            train_demand_model(business_id)
        except Exception:
            logger.exception("retrain failed for business %s", business_id)
    done["retrained"] = len(due)
    return JsonResponse({"status": "ok", "jobs": done})


def health(request):
    """For the platform's health check: 503 if the database is unreachable, so traffic moves elsewhere."""
    try:
        connection.ensure_connection()
    except Exception:
        return JsonResponse({"status": "error", "database": "unreachable"}, status=503)
    return JsonResponse({"status": "ok"})


# API clients get JSON errors, never Django's HTML pages.
def not_found(request, exception=None):
    if request.path.startswith("/api/"):
        return JsonResponse({"detail": "Not found."}, status=404)
    return defaults.page_not_found(request, exception)


def server_error(request):
    if request.path.startswith("/api/"):
        return JsonResponse({"detail": "Something went wrong on our side. Please try again."}, status=500)
    return defaults.server_error(request)
