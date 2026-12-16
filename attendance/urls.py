from django.urls import path

from . import views

urlpatterns = [
    path("", views.section_list, name="attendance_sections"),
    path("<int:pk>/", views.take_attendance, name="take_attendance"),
    path("<int:pk>/mark/", views.mark, name="mark_attendance"),
    path("<int:pk>/report/", views.report, name="attendance_report"),
]
