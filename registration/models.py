from django.conf import settings
from django.db import models
from catalog.models import Section, Term


class Plan(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CONFIRMED = "CONFIRMED", "Confirmed"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="plans")
    term = models.ForeignKey(Term, on_delete=models.CASCADE)
    status = models.CharField(max_length=10, choices=Status.choices,
                              default=Status.DRAFT)
    advisor_comment = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("student", "term")

    def total_credits(self):
        courses = {item.section.course for item in self.items.select_related("section__course")}
        return sum(c.credits for c in courses)

    def __str__(self):
        return f"{self.student.username} - {self.term} ({self.status})"


class PlanItem(models.Model):
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="items")
    section = models.ForeignKey(Section, on_delete=models.CASCADE)

    class Meta:
        unique_together = ("plan", "section")

    def __str__(self):
        return str(self.section)