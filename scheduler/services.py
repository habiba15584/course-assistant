from collections import defaultdict
from dataclasses import dataclass, field

from ortools.sat.python import cp_model

from catalog.models import Course, Section
from records.models import Enrollment

DAYS = ["SAT", "SUN", "MON", "TUE", "WED", "THU"]


# ---------- 1. Eligibility ----------
def passed_course_ids(student):
    return set(Enrollment.objects.filter(student=student, status="PASSED")
               .values_list("course_id", flat=True))


def check_eligibility(student, course, passed=None):
    """Returns (ok, reason, missing_prerequisites)."""
    passed = passed if passed is not None else passed_course_ids(student)
    if course.id in passed:
        return False, "Already passed", []
    missing = [p for p in course.prerequisites.all() if p.id not in passed]
    if missing:
        return False, "Missing prerequisites", missing
    return True, "Eligible", []


def eligible_courses(student, term):
    """Every course offered this term, marked eligible or not."""
    passed = passed_course_ids(student)
    offered = (Course.objects.filter(sections__term=term).distinct()
               .prefetch_related("prerequisites"))
    result = []
    for course in offered:
        ok, reason, missing = check_eligibility(student, course, passed)
        result.append({"course": course, "eligible": ok,
                       "reason": reason, "missing": missing})
    return result


def credit_limit(student):
    profile = getattr(student, "profile", None)
    return profile.max_credits() if profile else 18


# ---------- 2. Conflict detection ----------
def find_conflicts(sections):
    """Returns a list of (section_a, section_b) pairs that overlap."""
    sections = list(sections)
    clashes = []
    for i, a in enumerate(sections):
        for b in sections[i + 1:]:
            if a.clashes_with(b):
                clashes.append((a, b))
    return clashes


# ---------- 3. Schedule generator ----------
@dataclass
class Preferences:
    days_off: list = field(default_factory=list)   # e.g. ["THU"]
    prefer: str = "any"                            # "morning", "evening" or "any"
    max_options: int = 5


def generate_schedules(student, term, course_codes, prefs=None, time_limit=5.0):
    prefs = prefs or Preferences()
    courses = list(Course.objects.filter(code__in=course_codes))
    errors = []

    # Check the rules before solving
    passed = passed_course_ids(student)
    for c in courses:
        ok, reason, missing = check_eligibility(student, c, passed)
        if not ok:
            names = ", ".join(m.code for m in missing)
            errors.append(f"{c.code}: {reason} {names}".strip())
    total = sum(c.credits for c in courses)
    limit = credit_limit(student)
    if total > limit:
        errors.append(f"Total {total} credits is over your limit of {limit}.")
    if not courses or set(course_codes) != {c.code for c in courses}:
        errors.append("Choose valid course codes.")
    if any(d not in DAYS for d in prefs.days_off) or prefs.prefer not in ("any", "morning", "evening"):
        errors.append("Invalid schedule preferences.")
    if not 1 <= prefs.max_options <= 20:
        errors.append("Invalid number of timetable options.")
    if errors:
        return {"options": [], "errors": errors}

    from registration.validation import full_section_ids
    full = full_section_ids(term)
    all_sections = list(Section.objects.filter(term=term, course__in=courses).select_related("course"))
    sections = [s for s in all_sections if s.pk not in full]
    groups = defaultdict(list)               # (course, kind) -> sections to choose from
    for s in sections:
        groups[(s.course_id, s.kind)].append(s)
    for c in courses:
        required = {(s.course_id, s.kind) for s in all_sections if s.course_id == c.id}
        if not required or not required.issubset(groups):
            return {"options": [], "errors": [f"{c.code} has no available complete set of sections."]}

    model = cp_model.CpModel()
    x = {s.id: model.NewBoolVar(f"s{s.id}") for s in sections}

    # Rule: pick exactly ONE lecture / section / lab of each course
    for options in groups.values():
        model.AddExactlyOne(x[s.id] for s in options)

    # Rule: never pick two sections that clash
    for a, b in find_conflicts(sections):
        model.Add(x[a.id] + x[b.id] <= 1)

    # Preferences (lower score = better timetable)
    day_used = {d: model.NewBoolVar(f"day_{d}") for d in DAYS}
    for s in sections:
        model.AddImplication(x[s.id], day_used[s.day])
    penalty = [3 * day_used[d] for d in DAYS]                     # fewer days on campus
    penalty += [10 * day_used[d] for d in prefs.days_off]         # respect days off
    for s in sections:
        if prefs.prefer == "morning" and s.start.hour >= 12:
            penalty.append(x[s.id])
        if prefs.prefer == "evening" and s.start.hour < 12:
            penalty.append(x[s.id])
    model.Minimize(sum(penalty))

    # Find the best timetable, then the next best, and so on
    options = []
    for _ in range(prefs.max_options):
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = time_limit / prefs.max_options
        solver.parameters.num_workers = 1
        status = solver.Solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            break
        chosen = [s for s in sections if solver.Value(x[s.id])]
        options.append({
            "sections": sorted(chosen, key=lambda s: (DAYS.index(s.day), s.start)),
            "score": int(solver.ObjectiveValue()),
            "days": sorted({s.day for s in chosen}, key=DAYS.index),
        })
        # Block this exact timetable so the next solve finds a different one
        model.Add(sum(x[s.id] for s in chosen) <= len(chosen) - 1)

    if not options:
        errors.append("No timetable without clashes exists for these courses.")
    return {"options": options, "errors": errors}