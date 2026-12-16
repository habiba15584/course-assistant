from datetime import time

from django.test import TestCase

from accounts.models import StudentProfile, User
from catalog.models import Course, Section, Term
from records.models import Enrollment
from .services import check_eligibility, find_conflicts, generate_schedules


class SchedulerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.past = Term.objects.create(name="Fall")
        cls.term = Term.objects.create(name="Spring", is_current=True)
        cls.c101 = Course.objects.create(code="C101", name="Intro", credits=3)
        cls.c201 = Course.objects.create(code="C201", name="Data Structures", credits=3)
        cls.c201.prerequisites.add(cls.c101)
        cls.m101 = Course.objects.create(code="M101", name="Math", credits=3)
        cls.student = User.objects.create_user("s", password="x", role="STUDENT")
        StudentProfile.objects.create(user=cls.student, student_id="1", major="CS", gpa=1.5)

        def sec(course, group, day, start, end):
            return Section.objects.create(term=cls.term, course=course, kind="LEC",
                                          group=group, day=day,
                                          start=time(start), end=time(end))
        cls.a = sec(cls.c201, "1", "SUN", 9, 11)
        cls.b1 = sec(cls.m101, "1", "SUN", 10, 12)
        cls.b2 = sec(cls.m101, "2", "MON", 9, 11)

    def pass_c101(self):
        Enrollment.objects.create(student=self.student, course=self.c101,
                                  term=self.past, status="PASSED")

    def test_missing_prerequisite(self):
        ok, _, missing = check_eligibility(self.student, self.c201)
        self.assertFalse(ok)
        self.assertEqual(missing, [self.c101])

    def test_eligible_after_passing(self):
        self.pass_c101()
        ok, _, _ = check_eligibility(self.student, self.c201)
        self.assertTrue(ok)

    def test_conflict_detected(self):
        self.assertEqual(find_conflicts([self.a, self.b1, self.b2]), [(self.a, self.b1)])

    def test_generator_avoids_clash(self):
        self.pass_c101()
        result = generate_schedules(self.student, self.term, ["C201", "M101"])
        self.assertEqual(result["errors"], [])
        for option in result["options"]:
            self.assertEqual(find_conflicts(option["sections"]), [])
        self.assertIn(self.b2, result["options"][0]["sections"])

    def test_credit_limit(self):
        codes = []
        for i in range(4):
            Course.objects.create(code=f"X{i}", name="x", credits=4)
            codes.append(f"X{i}")
        result = generate_schedules(self.student, self.term, codes)
        self.assertTrue(any("limit" in e for e in result["errors"]))
