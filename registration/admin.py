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