from django.conf import settings
from django.db import models
from django.utils import timezone

from catalog.models import Section


class Attendance(models.Model):
    class Method(models.TextChoices):
        FACE = "FACE", "Face ID"
        MANUAL = "MANUAL", "Manual"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="attendance")
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="attendance")
    date = models.DateField(default=timezone.localdate)
    time = models.TimeField(auto_now_add=True)
    confidence = models.FloatField(null=True, blank=True)     # 0.0 – 1.0 from the face model
    method = models.CharField(max_length=6, choices=Method.choices, default=Method.FACE)

    class Meta:
        unique_together = ("student", "section", "date")      # once per class per day
        ordering = ["-date", "time"]

    def __str__(self):
        return f"{self.student} - {self.section.course.code} {self.date}"


class RegistrationVerification(models.Model):
    """One registration event per plan; legacy class attendance is preserved."""
    class Method(models.TextChoices):
        FACE = "FACE", "Face-assisted (staff confirmed)"
        MANUAL = "MANUAL", "Manual ID check"
        SELF = "SELF", "Student self check-in"
        SFACE = "SFACE", "Student face check-in (demo)"

    plan = models.OneToOneField("registration.Plan", on_delete=models.PROTECT,
                                related_name="verification")
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name="registration_verifications")
    verified_at = models.DateTimeField(auto_now_add=True)
    method = models.CharField(max_length=6, choices=Method.choices)
    confidence = models.FloatField(null=True, blank=True)

    def __str__(self):
        return f"{self.plan} - {self.verified_at:%Y-%m-%d}"
