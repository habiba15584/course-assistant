from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from catalog.models import Section
from .models import Attendance


class AttendanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed", verbosity=0)
        call_command("seed_attendance", verbosity=0)
        for name in ("advisor1", "student1"):
            u = User.objects.get(username=name)
            u.set_password("pass12345")
            u.save()
        cls.lec = Section.objects.get(course__code="CS201", kind="LEC")
        cls.other = Section.objects.get(course__code="AI301", kind="LEC")

    def setUp(self):
        self.client.login(username="advisor1", password="pass12345")

    def mark(self, section=None, **data):
        url = reverse("mark_attendance", args=[(section or self.lec).pk])
        return self.client.post(url, data).json()

    def test_pages_render(self):
        r = self.client.get(reverse("attendance_sections"))
        self.assertContains(r, "CS201")
        r = self.client.get(reverse("take_attendance", args=[self.lec.pk]))
        for name in ("Mona Ali", "Youssef Kamal", "Omar Hassan", "Karim Adel"):
            self.assertContains(r, name)
        self.assertContains(r, "hEEIIQMdp")
        self.assertEqual(self.client.get(reverse("attendance_report", args=[self.lec.pk])).status_code, 200)

    def test_face_match_marks_present_once(self):
        res = self.mark(label="Omar Hassan", confidence="0.97")
        self.assertEqual(res["status"], "marked")
        self.assertEqual(self.mark(label="omar hassan", confidence="0.99")["status"], "already")
        a = Attendance.objects.get()
        self.assertEqual(a.student.username, "student3")
        self.assertEqual(a.method, "FACE")
        self.assertContains(self.client.get(reverse("attendance_report", args=[self.lec.pk])), "100%")

    def test_low_confidence_and_no_face_are_ignored(self):
        self.assertEqual(self.mark(label="Mona Ali", confidence="0.55")["status"], "low_confidence")
        self.assertEqual(self.mark(label="No Face", confidence="0.99")["status"], "ignored")
        self.assertFalse(Attendance.objects.exists())

    def test_student_not_in_class(self):
        res = self.mark(section=self.other, label="Mona Ali", confidence="0.99")
        self.assertEqual(res["status"], "not_in_section")

    def test_manual_mark(self):
        karim = User.objects.get(username="student4")
        res = self.mark(student_id=karim.pk)
        self.assertEqual(res["status"], "marked")
        self.assertEqual(Attendance.objects.get().method, "MANUAL")

    def test_students_cannot_take_attendance(self):
        self.client.login(username="student1", password="pass12345")
        self.assertEqual(self.client.get(reverse("attendance_sections")).status_code, 403)
        self.assertEqual(self.client.post(reverse("mark_attendance", args=[self.lec.pk]),
                                          {"label": "Mona Ali", "confidence": "0.99"}).status_code, 403)
