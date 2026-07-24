from django.db import connection
from django.http import JsonResponse
from django.urls import path


def live(request):
    """The process is up. Never touches a dependency, so a slow database can't restart us."""
    return JsonResponse({"status": "ok"})


def ready(request):
    """The service can do its job, which means it can reach its database."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("health/live", live),
    path("health/ready", ready),
]
