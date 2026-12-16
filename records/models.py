from django.conf import settings
from django.db import models
from catalog.models import Course, Term


class Enrollment(models.Model):
    class Status(models.TextChoices):
        PASSED = "PASSED", "Passed"
        FAILED = "FAILED", "Failed"
        IN_PROGRESS = "IN_PROGRESS", "In progress"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="enrollments",
                                limit_choices_to={"role": "STUDENT"})
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    term = models.ForeignKey(Term, on_delete=models.CASCADE)
    grade = models.CharField(max_length=2, blank=True)          # A, B+, C...
    status = models.CharField(max_length=12, choices=Status.choices,
                              default=Status.IN_PROGRESS)

    class Meta:
        unique_together = ("student", "course", "term")

    def __str__(self):
        return f"{self.student.username} - {self.course.code} ({self.status})"