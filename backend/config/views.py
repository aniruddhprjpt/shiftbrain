from django.db import connection
from django.http import JsonResponse
from django.views import defaults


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
