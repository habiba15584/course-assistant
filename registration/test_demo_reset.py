from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from catalog.models import Section, Term
from attendance.models import RegistrationVerification
from registration.models import Plan, PlanItem
from records.models import Enrollment

class DemoResetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed", verbosity=0)
        cls.admin = User.objects.create_superuser("reset_admin", password="local-test-only")
        cls.student = User.objects.get(username="student1")
        cls.advisor = User.objects.get(username="advisor1")
        term = Term.objects.get(is_current=True)
        cls.plan, _ = Plan.objects.get_or_create(student=cls.student, term=term)
        cls.plan.status = Plan.Status.CONFIRMED
        cls.plan.save()
        cls.plan.items.all().delete()
        section = Section.objects.filter(term=term).first()
        PlanItem.objects.create(plan=cls.plan, section=section)
        Enrollment.objects.update_or_create(student=cls.student, term=term, course=section.course,
                                           defaults={"status":"IN_PROGRESS","grade":""})
        RegistrationVerification.objects.create(plan=cls.plan, verified_by=cls.advisor, method="MANUAL")

    def test_requires_admin_and_confirmation(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(reverse("registration_reset"), {"confirm":"yes"}).status_code,302)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("admin:index")), "Reset Registration")
        self.client.post(reverse("registration_reset"), {})
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.status,Plan.Status.CONFIRMED)

    def test_reset_keeps_accounts_and_past_grades(self):
        self.client.force_login(self.admin)
        past = Enrollment.objects.filter(student=self.student).exclude(term=self.plan.term).count()
        self.assertEqual(self.client.post(reverse("registration_reset"), {"confirm":"yes"}).status_code,302)
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.status,Plan.Status.DRAFT)
        self.assertFalse(self.plan.items.exists())
        self.assertFalse(RegistrationVerification.objects.filter(plan=self.plan).exists())
        self.assertEqual(Enrollment.objects.filter(student=self.student).exclude(term=self.plan.term).count(),past)
        self.assertTrue(User.objects.filter(pk=self.student.pk).exists())
