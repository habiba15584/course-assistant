from django.contrib import admin
from django.urls import include, path
from django.http import HttpResponse


def healthz(request):
    return HttpResponse("ok", content_type="text/plain")

urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),   # login / logout
    path("attendance/", include("attendance.urls")),
    path("", include("registration.urls")),
]
