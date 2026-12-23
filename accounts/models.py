from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = "STUDENT", "Student"
        ADVISOR = "ADVISOR", "Academic Advisor"
        ADMIN = "ADMIN", "Admin"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.role})"


class StudentProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="profile")
    student_id = models.CharField(max_length=20, unique=True)
    major = models.CharField(max_length=100)
    level = models.PositiveSmallIntegerField(default=1)          # year 1–4
    gpa = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    advisor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                null=True, blank=True, related_name="advisees",
                                limit_choices_to={"role": "ADVISOR"})

    face_label = models.CharField(max_length=150, blank=True, null=True, unique=True,
                                  help_text="Exact class label in the consented face model. Leave blank until assigned by an administrator.")

    # Store a small, sanitized JPEG in the database so the photo survives deployment restarts.
    profile_photo = models.BinaryField(blank=True, default=bytes, editable=False)
    profile_photo_updated = models.DateTimeField(null=True, blank=True, editable=False)

    @property
    def has_profile_photo(self):
        return bool(self.profile_photo)

    def max_credits(self):
        """Credit-hour limit depends on GPA."""
        if self.gpa >= 3.0:
            return 21
        if self.gpa >= 2.0:
            return 18
        return 12

    def __str__(self):
        return f"{self.student_id} - {self.user}"