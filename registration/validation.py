from collections import Counter
from catalog.models import Section
from scheduler.services import check_eligibility, credit_limit, find_conflicts, passed_course_ids
from .models import Plan, PlanItem


def full_section_ids(term, exclude_plan=None):
    items = PlanItem.objects.filter(plan__term=term, plan__status=Plan.Status.CONFIRMED)
    if exclude_plan is not None:
        items = items.exclude(plan=exclude_plan)
    counts = Counter(items.values_list("section_id", flat=True))
    return {s.pk for s in Section.objects.filter(term=term) if counts[s.pk] >= s.capacity}


def validate_sections(student, term, sections, exclude_plan=None):
    sections = list(sections)
    if not sections or any(s.term_id != term.pk for s in sections):
        return "Choose at least one valid course in this term."
    if not hasattr(student, "profile"):
        return "Student profile is missing. Contact the administrator."
    if find_conflicts(sections):
        return "The timetable contains overlapping classes."
    courses = {s.course for s in sections}
    if sum(c.credits for c in courses) > credit_limit(student):
        return "Credit limit exceeded."
    passed = passed_course_ids(student)
    for course in courses:
        if not check_eligibility(student, course, passed)[0]:
            return f"{course.code}: prerequisites not met or already passed."
        required = set(Section.objects.filter(term=term, course=course).values_list("kind", flat=True))
        chosen = [s.kind for s in sections if s.course_id == course.pk]
        if set(chosen) != required or len(chosen) != len(required):
            return f"{course.code}: choose exactly one of each required lecture, section or lab."
    if full_section_ids(term, exclude_plan) & {s.pk for s in sections}:
        return "One or more sections are full. Choose another timetable."
    return None
