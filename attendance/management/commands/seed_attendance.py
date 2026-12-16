from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import StudentProfile, User
from catalog.models import Course, Section, Term
from records.models import Enrollment
from registration.models import Plan, PlanItem

# The 4 people in the face model. Names must match the Teachable Machine class names.
FACE_STUDENTS = [
    # username, first, last, student_id, major
    ("student1", "Mona", "Ali", "S2026001", "Information Systems"),
    ("student2", "Youssef", "Kamal", "S2026002", "Computer Science"),
    ("student3", "Omar", "Hassan", "S2026003", "Computer Science"),
    ("student4", "Karim", "Adel", "S2026004", "Information Systems"),
]


class Command(BaseCommand):
    help = "Put the 4 face-model students into CS201 (approved plans) so attendance can be tested."

    @transaction.atomic
    def handle(self, *args, **options):
        term = Term.objects.get(is_current=True)
        past = Term.objects.get(name="Fall 2026")
        advisor = User.objects.get(username="advisor1")
        cs101 = Course.objects.get(code="CS101")
        cs201_sections = list(Section.objects.filter(
            term=term, course__code="CS201").exclude(kind="SEC", group="1"))  # LEC + SEC G2

        for username, first, last, sid, major in FACE_STUDENTS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"first_name": first, "last_name": last, "role": User.Role.STUDENT,
                          "email": f"{username}@example.com"})
            if created:
                user.set_unusable_password()
                user.save()
            StudentProfile.objects.get_or_create(user=user, defaults={
                "student_id": sid, "major": major, "level": 2, "gpa": 2.80, "advisor": advisor})
            Enrollment.objects.get_or_create(student=user, course=cs101, term=past,
                                             defaults={"grade": "B", "status": "PASSED"})

            plan, plan_created = Plan.objects.get_or_create(
                student=user, term=term, defaults={"status": Plan.Status.APPROVED})
            has_cs201 = plan.items.filter(section__course__code="CS201").exists()
            if not has_cs201:
                for s in cs201_sections:
                    PlanItem.objects.get_or_create(plan=plan, section=s)
            if plan_created or plan.status != Plan.Status.APPROVED:
                plan.status = Plan.Status.APPROVED
                plan.save()
            self.stdout.write(f"  {first} {last}: plan {plan.get_status_display()}, in CS201")

        self.stdout.write(self.style.SUCCESS("Done. Open Attendance → CS201 Lecture G1."))
