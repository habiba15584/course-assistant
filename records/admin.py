from django.contrib import admin
from .models import Enrollment


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "course", "term", "grade", "status")
    list_filter = ("status", "term")
    search_fields = ("student__username", "course__code")