from django.contrib import admin
from django.urls import include, path
from django.http import HttpResponse
from .demo_import import import_classroom_snapshot
from .registration_reset import registration_reset


def healthz(request):
    return HttpResponse("ok", content_type="text/plain")

urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("admin/classroom-import/", import_classroom_snapshot, name="classroom_import"),
    path("admin/reset-registration/", registration_reset, name="registration_reset"),
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),   # login / logout
    path("attendance/", include("attendance.urls")),
    path("", include("registration.urls")),
]
