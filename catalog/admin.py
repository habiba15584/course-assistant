from django.contrib import admin
from .models import Term, Course, Section


class SectionInline(admin.TabularInline):
    model = Section
    extra = 1


@admin.register(Term)
class TermAdmin(admin.ModelAdmin):
    list_display = ("name", "is_current", "registration_open")


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "credits", "level")
    search_fields = ("code", "name")
    list_filter = ("level",)
    filter_horizontal = ("prerequisites",)
    inlines = [SectionInline]


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ("course", "kind", "group", "day", "start", "end",
                    "room", "instructor", "capacity", "term")
    list_filter = ("term", "kind", "day")
    search_fields = ("course__code", "instructor")