from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import StudentProfile
from catalog.models import Section, Term
from records.models import Enrollment
from scheduler.services import (DAYS, Preferences, check_eligibility, credit_limit,
                                eligible_courses, find_conflicts, generate_schedules,
                                passed_course_ids)
from .models import Plan, PlanItem
from .validation import validate_sections

DAY_NAMES = dict(Section.Day.choices)


# ---------- helpers ----------
def role_required(role):
    """Only let users with this role open the page."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(request, *args, **kwargs):
            if request.user.role != role or request.user.is_superuser or (role == "STUDENT" and request.user.is_staff):
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapper
    return decorator


def current_term():
    return Term.objects.filter(is_current=True).first()


def week_view(sections):
    """Group sections by day for the weekly timetable: [(day name, [sections]), ...]"""
    return [(DAY_NAMES[d], sorted([s for s in sections if s.day == d], key=lambda s: s.start))
            for d in DAYS]


def credits_of(sections):
    return sum(c.credits for c in {s.course for s in sections})


# ---------- everyone ----------
@login_required
def home(request):
    if request.user.is_superuser or request.user.role == "ADMIN" or (request.user.is_staff and request.user.role != "ADVISOR"):
        return redirect("admin:index")
    if request.user.role == "ADVISOR":
        return redirect("advisor_dashboard")
    if request.user.role == "STUDENT":
        return redirect("student_dashboard")
    return redirect("admin:index")


# ---------- student pages ----------
@role_required("STUDENT")
def student_dashboard(request):
    term = current_term()
    history = (Enrollment.objects.filter(student=request.user)
               .select_related("course", "term").order_by("-term_id", "course__code"))
    passed = [e for e in history if e.status == "PASSED"]
    plan = Plan.objects.filter(student=request.user, term=term).first() if term else None
    return render(request, "student/dashboard.html", {
        "term": term,
        "profile": getattr(request.user, "profile", None),
        "history": history,
        "credits_done": sum(e.course.credits for e in passed),
        "limit": credit_limit(request.user),
        "plan": plan,
    })


@role_required("STUDENT")
def course_list(request):
    term = current_term()
    rows = eligible_courses(request.user, term) if term else []
    rows.sort(key=lambda r: (not r["eligible"], r["course"].code))
    return render(request, "student/courses.html", {"term": term, "rows": rows})


@role_required("STUDENT")
def generate(request):
    term = current_term()
    if not term:
        messages.error(request, "There is no current term yet.")
        return redirect("student_dashboard")

    eligible = [r["course"] for r in eligible_courses(request.user, term) if r["eligible"]]
    selected, prefs, result = [], Preferences(), None

    if request.method == "POST":
        selected = request.POST.getlist("courses")
        prefs = Preferences(days_off=request.POST.getlist("days_off"),
                            prefer=request.POST.get("prefer", "any"))
        if not selected:
            messages.error(request, "Choose at least one course.")
        elif not hasattr(request.user, "profile"):
            messages.error(request, "Student profile is missing. Contact the administrator.")
        elif not term.registration_open:
            messages.error(request, "Registration is closed.")
        else:
            result = generate_schedules(request.user, term, selected, prefs)
            for opt in result["options"]:
                opt["week"] = week_view(opt["sections"])
                opt["ids"] = ",".join(str(s.id) for s in opt["sections"])
                opt["credits"] = credits_of(opt["sections"])

    return render(request, "student/generate.html", {
        "term": term,
        "eligible": eligible,
        "selected": selected,
        "prefs": prefs,
        "days": [(d, DAY_NAMES[d]) for d in DAYS],
        "limit": credit_limit(request.user),
        "result": result,
    })


@role_required("STUDENT")
@require_POST
def choose_option(request):
    term = current_term()
    if not term or not term.registration_open:
        messages.error(request, "Registration is closed.")
        return redirect("generate")

    try:
        ids = [int(i) for i in request.POST.get("ids", "").split(",")]
    except ValueError:
        ids = []
    sections = list(Section.objects.filter(id__in=ids, term=term).select_related("course"))
    error = validate_sections(request.user, term, sections)
    if len(ids) != len(sections) or error:
        messages.error(request, error or "Invalid timetable. Please generate again.")
        return redirect("generate")

    with transaction.atomic():
        plan, _ = Plan.objects.select_for_update().get_or_create(student=request.user, term=term)
        if plan.status in (Plan.Status.SUBMITTED, Plan.Status.APPROVED, Plan.Status.CONFIRMED):
            messages.error(request, "Your plan is locked. Contact your advisor.")
            return redirect("my_plan")
        plan.items.all().delete()
        PlanItem.objects.bulk_create([PlanItem(plan=plan, section=s) for s in sections])
        plan.status = Plan.Status.DRAFT
        plan.advisor_comment = ""
        plan.save()
    messages.success(request, "Timetable saved to your plan. Review it and submit to your advisor.")
    return redirect("my_plan")


@role_required("STUDENT")
def my_plan(request):
    term = current_term()
    plan = Plan.objects.filter(student=request.user, term=term).first() if term else None
    sections = [i.section for i in plan.items.select_related("section__course")] if plan else []
    return render(request, "student/plan.html", {
        "term": term, "plan": plan, "week": week_view(sections),
        "sections": sections, "credits": credits_of(sections),
    })


@role_required("STUDENT")
@require_POST
def submit_plan(request):
    term = current_term()
    with transaction.atomic():
        plan = Plan.objects.select_for_update().filter(student=request.user, term=term).first()
        if not term or not term.registration_open or not plan or plan.status != Plan.Status.DRAFT:
            messages.error(request, "No open draft plan to submit.")
        else:
            error = validate_sections(request.user, term, [i.section for i in plan.items.select_related("section__course")])
            if error:
                messages.error(request, error)
            elif not request.user.profile.advisor_id:
                messages.error(request, "No academic advisor assigned.")
            else:
                plan.status = Plan.Status.SUBMITTED
                plan.save()
                messages.success(request, "Plan submitted to your advisor.")
    return redirect("my_plan")


# ---------- advisor pages ----------
@role_required("ADVISOR")
def advisor_dashboard(request):
    term = current_term()
    students = (StudentProfile.objects.filter(advisor=request.user)
                .select_related("user").order_by("student_id"))
    plans = (Plan.objects.filter(term=term, student__profile__advisor=request.user)
             .select_related("student__profile").order_by("status", "-updated"))
    return render(request, "advisor/dashboard.html",
                  {"term": term, "students": students, "plans": plans})


@role_required("ADVISOR")
def review_plan(request, pk):
    plan = get_object_or_404(Plan, pk=pk, student__profile__advisor=request.user)
    if request.method == "POST":
        action = request.POST.get("action")
        with transaction.atomic():
            plan = get_object_or_404(Plan.objects.select_for_update(), pk=pk, student__profile__advisor=request.user)
            if plan.status != Plan.Status.SUBMITTED or not plan.term.is_current or not plan.term.registration_open:
                messages.error(request, "Only submitted plans in an open current term can be reviewed.")
            elif action in ("approve", "reject"):
                error = validate_sections(plan.student, plan.term, [i.section for i in plan.items.select_related("section__course")]) if action == "approve" else None
                if error:
                    messages.error(request, error)
                else:
                    plan.status = Plan.Status.APPROVED if action == "approve" else Plan.Status.REJECTED
                    plan.advisor_comment = request.POST.get("comment", "").strip()
                    plan.save()
                    messages.success(request, f"Plan {plan.get_status_display().lower()}.")
            return redirect("advisor_dashboard")
    sections = [i.section for i in plan.items.select_related("section__course")]
    return render(request, "advisor/review.html", {
        "plan": plan, "profile": plan.student.profile,
        "week": week_view(sections), "sections": sections, "credits": credits_of(sections),
        "limit": credit_limit(plan.student),
    })
