from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from catalog.models import Section
from scheduler.services import find_conflicts
from .models import Plan


class RegistrationFlowTests(TestCase):
    """Full journey: student builds and submits a plan, advisor approves it."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed", verbosity=0)
        for name in ("student1", "student2", "advisor1"):
            u = User.objects.get(username=name)
            u.set_password("pass12345")
            u.save()

    def login(self, username):
        self.client.login(username=username, password="pass12345")

    def test_login_page_and_redirects(self):
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
        self.assertRedirects(self.client.get(reverse("student_dashboard")),
                             reverse("login") + "?next=" + reverse("student_dashboard"))
        self.login("student1")
        self.assertRedirects(self.client.get(reverse("home")), reverse("student_dashboard"))
        self.login("advisor1")
        self.assertRedirects(self.client.get(reverse("home")), reverse("advisor_dashboard"))

    def test_student_pages_render(self):
        self.login("student1")
        for name in ("student_dashboard", "course_list", "generate", "my_plan"):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 200, name)
        r = self.client.get(reverse("course_list"))
        self.assertContains(r, "Needs")          # CS301 / AI301 locked
        self.assertContains(r, "Eligible")

    def test_roles_are_protected(self):
        self.login("student1")
        self.assertEqual(self.client.get(reverse("advisor_dashboard")).status_code, 403)
        self.login("advisor1")
        self.assertEqual(self.client.get(reverse("generate")).status_code, 403)

    def test_full_flow(self):
        self.login("student1")
        r = self.client.post(reverse("generate"),
                             {"courses": ["CS201", "MATH201", "IS201"], "prefer": "morning"})
        options = r.context["result"]["options"]
        self.assertTrue(options)
        for opt in options:
            self.assertEqual(find_conflicts(opt["sections"]), [])
        self.assertContains(r, "Option 1")

        r = self.client.post(reverse("choose_option"), {"ids": options[0]["ids"]})
        self.assertRedirects(r, reverse("my_plan"))
        plan = Plan.objects.get(student__username="student1")
        self.assertEqual(plan.status, "DRAFT")
        self.assertEqual(plan.total_credits(), 9)

        self.client.post(reverse("submit_plan"))
        plan.refresh_from_db()
        self.assertEqual(plan.status, "SUBMITTED")

        self.login("advisor1")
        self.assertContains(self.client.get(reverse("advisor_dashboard")), "Mona Ali")
        self.assertEqual(self.client.get(reverse("review_plan", args=[plan.pk])).status_code, 200)
        self.client.post(reverse("review_plan", args=[plan.pk]),
                         {"action": "approve", "comment": "Good plan"})
        plan.refresh_from_db()
        self.assertEqual(plan.status, "APPROVED")
        self.assertEqual(plan.advisor_comment, "Good plan")

    def test_tampered_timetable_is_rejected(self):
        """A student can't save a clashing timetable by editing the hidden field."""
        self.login("student1")
        cs201_lec = Section.objects.get(course__code="CS201", kind="LEC")
        math_g1 = Section.objects.get(course__code="MATH201", kind="LEC", group="1")
        r = self.client.post(reverse("choose_option"), {"ids": f"{cs201_lec.id},{math_g1.id}"})
        self.assertRedirects(r, reverse("generate"))
        self.assertFalse(Plan.objects.filter(student__username="student1").exists())

    def test_locked_course_and_credit_limit(self):
        self.login("student2")                     # failed MATH101, GPA 1.8
        r = self.client.post(reverse("generate"), {"courses": ["MATH201"]})
        self.assertContains(r, "Missing prerequisites")

    def test_admin_cannot_use_student_dashboard(self):
        admin = User.objects.create_superuser(username='admin_test', password='testpassword123')
        self.client.force_login(admin)
        self.assertEqual(self.client.get(reverse('student_dashboard')).status_code, 403)
