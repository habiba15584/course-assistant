from django.contrib import admin

from .models import Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("student", "section", "date", "time", "method", "confidence")
    list_filter = ("date", "method", "section__course")
    search_fields = ("student__username", "student__first_name", "student__last_name")
