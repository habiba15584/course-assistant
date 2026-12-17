"""One-time, explicitly enabled reset of the confirmed classroom demo plan."""
import os
from django.db import migrations


def reset_demo(apps, schema_editor):
    if os.getenv('RESET_DEMO_REGISTRATION') != 'student1-plan1':
        return
    Plan = apps.get_model('registration', 'Plan')
    Verification = apps.get_model('attendance', 'RegistrationVerification')
    Enrollment = apps.get_model('records', 'Enrollment')
    plan = Plan.objects.select_for_update().filter(
        pk=1, student__username='student1', student__first_name='Demo',
        student__last_name='Student', student__role='STUDENT',
        student__profile__student_id='S2026001', term__is_current=True,
        term__registration_open=True, term__name='Spring 2027',
        status='CONFIRMED',
    ).first()
    if not plan:
        print('Demo reset skipped: exact confirmed demo plan not found.')
        return
    verification = Verification.objects.filter(
        plan=plan, method='MANUAL', verified_by__username='advisor1'
    ).first()
    if not verification:
        print('Demo reset skipped: expected manual confirmation not found.')
        return
    courses = set(plan.items.values_list('section__course_id', flat=True))
    enrollments = Enrollment.objects.filter(
        student_id=plan.student_id, term_id=plan.term_id,
        course_id__in=courses
    )
    if not courses or enrollments.count() != len(courses) or enrollments.exclude(
        status='IN_PROGRESS', grade=''
    ).exists():
        print('Demo reset skipped: enrollments do not match the ungraded demo registration.')
        return
    enrollments.delete()
    verification.delete()
    plan.status = 'APPROVED'
    plan.save(update_fields=['status', 'updated'])
    print('Demo reset complete: student1 plan 1 is APPROVED; selected timetable retained.')


class Migration(migrations.Migration):
    dependencies = [
        ('attendance', '0004_student_face_checkin'),
        ('accounts', '0002_studentprofile_face_label'),
        ('records', '0001_initial'),
    ]
    operations = [migrations.RunPython(reset_demo, migrations.RunPython.noop)]
