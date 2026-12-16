from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),   # login / logout
    path("attendance/", include("attendance.urls")),
    path("", include("registration.urls")),
]
