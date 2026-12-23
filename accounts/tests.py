from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import StudentProfile, User


class ProfilePhotoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user(
            username="mona", first_name="Mona", last_name="Ali", password="test-pass")
        cls.profile = StudentProfile.objects.create(
            user=cls.student, student_id="S100", major="Information Systems", level=2, gpa=3.2)
        cls.other = User.objects.create_user(username="other", password="test-pass")
        StudentProfile.objects.create(user=cls.other, student_id="S101", major="Computer Science")

    def image_upload(self, name="profile.png", color="red"):
        buf = BytesIO()
        Image.new("RGB", (800, 700), color).save(buf, format="PNG")
        return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")

    def test_upload_persists_and_is_displayed_after_login(self):
        self.client.force_login(self.student)
        response = self.client.post(reverse("upload_profile_photo"), {"photo": self.image_upload()})
        self.assertRedirects(response, reverse("student_dashboard"))
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.has_profile_photo)
        self.assertIsNotNone(self.profile.profile_photo_updated)
        with Image.open(BytesIO(self.profile.profile_photo)) as photo:
            self.assertEqual(photo.format, "JPEG")
            self.assertLessEqual(max(photo.size), 512)
        self.client.logout()
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("student_dashboard")), "Change profile photo")
        response = self.client.get(reverse("profile_photo"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, self.profile.profile_photo)

    def test_photo_is_private_and_invalid_upload_does_not_change_existing(self):
        self.client.force_login(self.student)
        self.client.post(reverse("upload_profile_photo"), {"photo": self.image_upload()})
        self.profile.refresh_from_db()
        original = bytes(self.profile.profile_photo)
        self.client.post(reverse("upload_profile_photo"), {"photo": SimpleUploadedFile("bad.png", b"not an image")})
        self.profile.refresh_from_db()
        self.assertEqual(bytes(self.profile.profile_photo), original)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("profile_photo")).status_code, 404)
        self.client.post(reverse("upload_profile_photo"), {"photo": self.image_upload(color="blue")})
        self.profile.refresh_from_db()
        self.assertEqual(bytes(self.profile.profile_photo), original)

    def test_remove_and_access_control(self):
        self.assertEqual(self.client.get(reverse("profile_photo")).status_code, 302)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("upload_profile_photo")).status_code, 405)
        self.client.post(reverse("upload_profile_photo"), {"photo": self.image_upload()})
        self.client.post(reverse("remove_profile_photo"))
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.has_profile_photo)
        self.assertEqual(self.client.get(reverse("profile_photo")).status_code, 404)
        self.assertContains(self.client.get(reverse("student_dashboard")), "Upload profile photo")

    def test_student_attendance_is_read_only(self):
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("student_attendance")), "My attendance")
