import math
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from catalog.models import Section, Term
from records.models import Enrollment
from registration.models import Plan
from registration.validation import validate_sections
from .models import RegistrationVerification


def staff_only(view):
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not (request.user.is_superuser or request.user.is_staff or request.user.role in ('ADVISOR', 'ADMIN')):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper


def permitted_plans(user):
    plans = Plan.objects.select_related('student', 'term')
    if not (user.is_superuser or user.role == 'ADMIN' or (user.is_staff and user.role != 'ADVISOR')):
        plans = plans.filter(student__profile__advisor=user)
    return plans


@staff_only
def registration_list(request):
    term = Term.objects.filter(is_current=True).first()
    plans = permitted_plans(request.user).filter(term=term, status__in=[Plan.Status.APPROVED, Plan.Status.CONFIRMED]).order_by('status', 'student__username')
    return render(request, 'attendance/sections.html', {'term': term, 'plans': plans})


@staff_only
def verify_registration(request, pk):
    plan = get_object_or_404(permitted_plans(request.user), pk=pk)
    return render(request, 'attendance/take.html', {
        'plan': plan,
        'sections': [i.section for i in plan.items.select_related('section__course')],
        'model_url': getattr(settings, 'TM_MODEL_URL', 'https://teachablemachine.withgoogle.com/models/hEEIIQMdp/'),
        'threshold': getattr(settings, 'FACE_THRESHOLD', 0.80),
        'expected_name': plan.student.get_full_name().strip(),
    })


@staff_only
@require_POST
def confirm_registration(request, pk):
    def back(error):
        messages.error(request, error)
        return redirect('verify_registration', pk=pk)

    with transaction.atomic():
        plan = get_object_or_404(permitted_plans(request.user).select_for_update(), pk=pk)
        if plan.status == Plan.Status.CONFIRMED:
            messages.info(request, 'Registration has already been confirmed.')
            return redirect('verify_registration', pk=pk)
        term = Term.objects.select_for_update().get(pk=plan.term_id)
        if plan.status != Plan.Status.APPROVED or not term.is_current or not term.registration_open:
            return back('Only approved plans in the open current term can be confirmed.')
        if request.POST.get('checked') != 'yes':
            return back('Staff must confirm that the student is physically present and their identity was checked.')
        method = request.POST.get('method')
        confidence = None
        if method == RegistrationVerification.Method.FACE:
            try:
                confidence = float(request.POST.get('confidence', ''))
            except (ValueError, TypeError):
                return back('Invalid model confidence.')
            expected = plan.student.get_full_name().strip().casefold()
            if (not expected or expected in {'no face', 'nothing', 'background'} or
                request.POST.get('label', '').strip().casefold() != expected or
                not math.isfinite(confidence) or not getattr(settings, 'FACE_THRESHOLD', 0.80) <= confidence <= 1):
                return back('Face suggestion does not match this student. Retry or check a student ID manually.')
        elif method != RegistrationVerification.Method.MANUAL:
            return back('Choose a valid verification method.')
        error = finalize_plan(plan, term, request.user, method, confidence)
        if error:
            return back(error)
    messages.success(request, 'Registration confirmed. Courses have been added to the student transcript.')
    return redirect('verify_registration', pk=pk)


def finalize_plan(plan, term, user, method, confidence=None):
    """Caller holds plan/term locks inside an atomic transaction."""
    sections = [i.section for i in plan.items.select_related('section__course')]
    list(Section.objects.select_for_update().filter(pk__in=[s.pk for s in sections]).order_by('pk'))
    error = validate_sections(plan.student, term, sections, exclude_plan=plan)
    if error:
        return error
    RegistrationVerification.objects.create(plan=plan, verified_by=user, method=method, confidence=confidence)
    for course_id in {s.course_id for s in sections}:
        Enrollment.objects.get_or_create(student=plan.student, term=term, course_id=course_id,
                                         defaults={'status': Enrollment.Status.IN_PROGRESS})
    plan.status = Plan.Status.CONFIRMED
    plan.save(update_fields=['status', 'updated'])
    return None


@login_required
def student_attendance(request):
    if request.user.role != 'STUDENT' or request.user.is_staff or request.user.is_superuser:
        raise PermissionDenied
    if request.method not in ('GET', 'POST'):
        from django.http import HttpResponseNotAllowed
        return HttpResponseNotAllowed(['GET', 'POST'])
    term = Term.objects.filter(is_current=True).first()
    plan = Plan.objects.filter(student=request.user, term=term).first() if term else None
    profile = getattr(request.user, 'profile', None)
    expected = (getattr(profile, 'face_label', None) or '').strip()
    model_url = getattr(settings, 'TM_MODEL_URL', '') if getattr(settings, 'DEMO_FACE_CHECKIN', False) else ''
    threshold = getattr(settings, 'FACE_THRESHOLD', 0.80)
    if request.method == 'GET':
        return render(request, 'attendance/student.html', {'plan': plan, 'term': term,
                      'model_url': model_url, 'expected_name': expected, 'threshold': threshold})
    if not plan:
        messages.error(request, 'No registration plan is available.')
        return redirect('student_attendance')
    with transaction.atomic():
        plan = get_object_or_404(Plan.objects.select_for_update(), pk=plan.pk, student=request.user)
        term = Term.objects.select_for_update().get(pk=plan.term_id)
        if plan.status == Plan.Status.CONFIRMED:
            messages.info(request, 'Registration has already been confirmed.')
            return redirect('student_attendance')
        if plan.status != Plan.Status.APPROVED or not term.is_current or not term.registration_open:
            messages.error(request, 'Your advisor must approve your plan before you can check in.')
            return redirect('student_attendance')
        if not model_url or not expected or expected.casefold() in {'no face', 'nothing', 'background', 'unknown'}:
            messages.error(request, 'Face ID is not configured for your account. Contact the administrator.')
            return redirect('student_attendance')
        try:
            confidence = float(request.POST.get('confidence', ''))
        except (TypeError, ValueError):
            confidence = 0
        if (request.POST.get('checked') != 'yes' or request.POST.get('label', '').strip() != expected
                or not math.isfinite(confidence) or not threshold <= confidence <= 1):
            messages.error(request, 'Face match unsuccessful. Please try again.')
            return redirect('student_attendance')
        # Classroom demo only: client-side predictions are not cryptographic evidence of identity.
        error = finalize_plan(plan, term, request.user, RegistrationVerification.Method.SFACE, confidence)
        if error:
            messages.error(request, error)
            return redirect('student_attendance')
    messages.success(request, 'Attendance recorded. Your registration is confirmed.')
    return redirect('student_attendance')
