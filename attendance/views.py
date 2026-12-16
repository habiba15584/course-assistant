from functools import wraps

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User
from catalog.models import Section, Term
from .models import Attendance

# Your Teachable Machine model. Can be changed with the TM_MODEL_URL setting.
MODEL_URL = getattr(settings, "TM_MODEL_URL",
                    "https://teachablemachine.withgoogle.com/models/hEEIIQMdp/")
THRESHOLD = getattr(settings, "FACE_THRESHOLD", 0.80)   # only accept matches ≥ 80 %
NO_FACE_LABELS = {"no face", "nothing", "background"}

# Python weekday (Mon = 0) -> our day codes
WEEKDAY_CODE = {5: "SAT", 6: "SUN", 0: "MON", 1: "TUE", 2: "WED", 3: "THU"}


def staff_only(view):
    """Advisors, admins and staff can take attendance. Students can't."""
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        u = request.user
        if not (u.is_staff or u.is_superuser or u.role in ("ADVISOR", "ADMIN")):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper


def roster(section):
    """Students whose APPROVED plan includes this section."""
    return (User.objects.filter(plans__term=section.term, plans__status="APPROVED",
                                plans__items__section=section)
            .distinct().order_by("first_name", "last_name"))


@staff_only
def section_list(request):
    term = Term.objects.filter(is_current=True).first()
    today = timezone.localdate()
    today_code = WEEKDAY_CODE.get(today.weekday())
    sections = (Section.objects.filter(term=term).select_related("course")
                .order_by("course__code", "kind", "group")) if term else []
    rows = []
    for s in sections:
        students = roster(s)
        present = Attendance.objects.filter(section=s, date=today).count()
        rows.append({"section": s, "count": students.count(), "present": present,
                     "today": s.day == today_code})
    rows.sort(key=lambda r: (not r["today"], r["section"].start))
    return render(request, "attendance/sections.html",
                  {"term": term, "rows": rows, "today": today})


@staff_only
def take_attendance(request, pk):
    section = get_object_or_404(Section.objects.select_related("course", "term"), pk=pk)
    today = timezone.localdate()
    present = {a.student_id: a for a in Attendance.objects.filter(section=section, date=today)}
    students = [{"user": u, "record": present.get(u.id)} for u in roster(section)]
    return render(request, "attendance/take.html", {
        "section": section, "students": students, "today": today,
        "model_url": MODEL_URL, "threshold": THRESHOLD,
        "threshold_pct": int(THRESHOLD * 100),
    })


@staff_only
@require_POST
def mark(request, pk):
    """Called by the webcam page (face match) or the Mark button (manual)."""
    section = get_object_or_404(Section, pk=pk)
    students = roster(section)
    today = timezone.localdate()

    student_id = request.POST.get("student_id")
    if student_id:                                   # manual mark by the teacher
        student = students.filter(pk=student_id).first()
        if not student:
            return JsonResponse({"status": "not_in_section"}, status=400)
        record, created = Attendance.objects.get_or_create(
            student=student, section=section, date=today,
            defaults={"method": Attendance.Method.MANUAL})
        return JsonResponse({"status": "marked" if created else "already",
                             "student_id": student.id, "name": student.get_full_name(),
                             "time": record.time.strftime("%H:%M")})

    label = request.POST.get("label", "").strip()
    try:
        confidence = float(request.POST.get("confidence", 0))
    except ValueError:
        confidence = 0.0
    if not label or label.lower() in NO_FACE_LABELS:
        return JsonResponse({"status": "ignored"})
    if confidence < THRESHOLD:
        return JsonResponse({"status": "low_confidence", "name": label})

    match = next((s for s in students if s.get_full_name().lower() == label.lower()), None)
    if not match:
        return JsonResponse({"status": "not_in_section", "name": label})

    record, created = Attendance.objects.get_or_create(
        student=match, section=section, date=today,
        defaults={"confidence": round(confidence, 3), "method": Attendance.Method.FACE})
    return JsonResponse({"status": "marked" if created else "already",
                         "student_id": match.id, "name": match.get_full_name(),
                         "time": record.time.strftime("%H:%M"),
                         "confidence": round(confidence * 100)})


@staff_only
def report(request, pk):
    section = get_object_or_404(Section.objects.select_related("course"), pk=pk)
    records = Attendance.objects.filter(section=section)
    dates = sorted({r.date for r in records}, reverse=True)
    seen = {(r.student_id, r.date): r for r in records}
    rows = []
    for u in roster(section):
        cells = [seen.get((u.id, d)) for d in dates]
        attended = sum(1 for c in cells if c)
        rows.append({"user": u, "cells": cells, "attended": attended,
                     "pct": round(100 * attended / len(dates)) if dates else 0})
    return render(request, "attendance/report.html",
                  {"section": section, "dates": dates, "rows": rows})
