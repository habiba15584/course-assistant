from django.core.exceptions import ValidationError
from django.db import models


class Term(models.Model):
    name = models.CharField(max_length=50, unique=True)        # "Spring 2027"
    is_current = models.BooleanField(default=False)
    registration_open = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class Course(models.Model):
    code = models.CharField(max_length=10, unique=True)        # CS301
    name = models.CharField(max_length=200)
    credits = models.PositiveSmallIntegerField(default=3)
    level = models.PositiveSmallIntegerField(default=1)
    description = models.TextField(blank=True)
    prerequisites = models.ManyToManyField("self", symmetrical=False, blank=True,
                                           related_name="unlocks")

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class Section(models.Model):
    class Kind(models.TextChoices):
        LECTURE = "LEC", "Lecture"
        SECTION = "SEC", "Section"
        LAB = "LAB", "Lab"

    class Day(models.TextChoices):
        SAT = "SAT", "Saturday"
        SUN = "SUN", "Sunday"
        MON = "MON", "Monday"
        TUE = "TUE", "Tuesday"
        WED = "WED", "Wednesday"
        THU = "THU", "Thursday"

    term = models.ForeignKey(Term, on_delete=models.CASCADE, related_name="sections")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="sections")
    kind = models.CharField(max_length=3, choices=Kind.choices)
    group = models.CharField(max_length=10, default="1")       # group 1, 2, 3...
    day = models.CharField(max_length=3, choices=Day.choices)
    start = models.TimeField()
    end = models.TimeField()
    room = models.CharField(max_length=50, blank=True)
    instructor = models.CharField(max_length=100, blank=True)
    capacity = models.PositiveIntegerField(default=40)

    class Meta:
        ordering = ["course__code", "kind", "group"]

    def clean(self):
        if self.start and self.end and self.end <= self.start:
            raise ValidationError("End time must be after start time.")

    def clashes_with(self, other):
        return (self.day == other.day
                and self.start < other.end and other.start < self.end)

    def __str__(self):
        return (f"{self.course.code} {self.get_kind_display()} G{self.group} "
                f"({self.day} {self.start:%H:%M}-{self.end:%H:%M})")