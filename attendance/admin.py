from django.contrib import admin
from .models import Attendance, RegistrationVerification


@admin.register(RegistrationVerification)
class RegistrationVerificationAdmin(admin.ModelAdmin):
    list_display = ('plan', 'verified_by', 'verified_at', 'method', 'confidence')
    list_filter = ('method', 'verified_at')
    search_fields = ('plan__student__username', 'plan__student__first_name', 'plan__student__last_name')
    readonly_fields = ('plan', 'verified_by', 'verified_at', 'method', 'confidence')
    def has_add_permission(self, request): return False
    def has_delete_permission(self, request, obj=None): return False


@admin.register(Attendance)
class LegacyAttendanceAdmin(admin.ModelAdmin):
    list_display = ('student', 'section', 'date', 'time', 'method', 'confidence')
    readonly_fields = ('student', 'section', 'date', 'time', 'method', 'confidence')
    def has_add_permission(self, request): return False
    def has_delete_permission(self, request, obj=None): return False
