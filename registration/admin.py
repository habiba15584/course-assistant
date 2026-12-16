from django.contrib import admin
from .models import Plan, PlanItem


class PlanItemInline(admin.TabularInline):
    model = PlanItem
    extra = 0


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("student", "term", "status", "updated")
    list_filter = ("status", "term")
    inlines = [PlanItemInline]
    def get_readonly_fields(self, request, obj=None):
        return ('status', 'student', 'term') if obj else ('status',)

    def get_inline_instances(self, request, obj=None):
        if obj and obj.status in (Plan.Status.APPROVED, Plan.Status.SUBMITTED, Plan.Status.CONFIRMED):
            return []
        return super().get_inline_instances(request, obj)

    def has_delete_permission(self, request, obj=None):
        return not (obj and obj.status == Plan.Status.CONFIRMED) and super().has_delete_permission(request, obj)
