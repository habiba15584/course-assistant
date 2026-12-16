from datetime import time
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User, StudentProfile
from catalog.models import Term, Course, Section
from records.models import Enrollment

T = time.fromisoformat

COURSES = [
    ("CS101", "Introduction to Programming", 3, 1, []),
    ("MATH101", "Calculus I", 3, 1, []),
    ("IS101", "Introduction to Information Systems", 3, 1, []),
    ("CS201", "Data Structures", 3, 2, ["CS101"]),
    ("MATH201", "Discrete Mathematics", 3, 2, ["MATH101"]),
    ("IS201", "Systems Analysis and Design", 3, 2, ["IS101"]),
    ("CS202", "Object-Oriented Programming", 3, 2, ["CS101"]),
    ("DB201", "Database Systems", 3, 2, ["CS101", "IS101"]),
    ("CS301", "Algorithms", 3, 3, ["CS201", "MATH201"]),
    ("AI301", "Introduction to Artificial Intelligence", 3, 3, ["CS201"]),
]

SECTIONS = [
    ("CS201", "LEC", "1", "SUN", "09:00", "11:00", "Hall A", "Dr. Ahmed Hassan"),
    ("CS201", "SEC", "1", "TUE", "11:00", "12:30", "Lab 1", "Eng. Sara Adel"),
    ("CS201", "SEC", "2", "WED", "13:00", "14:30", "Lab 1", "Eng. Sara Adel"),
    ("MATH201", "LEC", "1", "SUN", "09:00", "11:00", "Hall B", "Dr. Nour Samir"),
    ("MATH201", "LEC", "2", "MON", "12:00", "14:00", "Hall B", "Dr. Nour Samir"),
    ("MATH201", "SEC", "1", "THU", "09:00", "10:30", "Room 12", "Eng. Omar Fathy"),
    ("IS201", "LEC", "1", "MON", "09:00", "11:00", "Hall C", "Dr. Heba Mostafa"),
    ("IS201", "SEC", "1", "TUE", "11:00", "12:30", "Room 5", "Eng. Mai Tarek"),
    ("IS201", "SEC", "2", "THU", "11:00", "12:30", "Room 5", "Eng. Mai Tarek"),
    ("CS202", "LEC", "1", "TUE", "09:00", "11:00", "Hall A", "Dr. Karim Youssef"),
    ("CS202", "LAB", "1", "WED", "09:00", "11:00", "Lab 2", "Eng. Ali Hamdy"),
    ("CS202", "LAB", "2", "SAT", "10:00", "12:00", "Lab 2", "Eng. Ali Hamdy"),
    ("DB201", "LEC", "1", "WED", "11:00", "13:00", "Hall C", "Dr. Rania Fouad"),
    ("DB201", "LAB", "1", "MON", "14:00", "16:00", "Lab 3", "Eng. Hany Saleh"),
    ("DB201", "LAB", "2", "SUN", "12:00", "14:00", "Lab 3", "Eng. Hany Saleh"),
    ("CS301", "LEC", "1", "SAT", "09:00", "11:00", "Hall A", "Dr. Ahmed Hassan"),
    ("CS301", "SEC", "1", "SAT", "11:00", "12:30", "Lab 1", "Eng. Sara Adel"),
    ("AI301", "LEC", "1", "THU", "13:00", "15:00", "Hall B", "Dr. Karim Youssef"),
    ("AI301", "SEC", "1", "THU", "15:00", "16:30", "Lab 2", "Eng. Ali Hamdy"),
]


class Command(BaseCommand):
    help = "Fill the database with test courses and sections (safe to run more than once)."

    @transaction.atomic
    def handle(self, *args, **options):
        past, _ = Term.objects.get_or_create(name="Fall 2026")
        current, _ = Term.objects.update_or_create(
            name="Spring 2027", defaults={"is_current": True, "registration_open": True})

        courses = {}
        for code, name, credits, level, _ in COURSES:
            courses[code], _ = Course.objects.update_or_create(
                code=code, defaults={"name": name, "credits": credits, "level": level})
        for code, *_, prereqs in COURSES:
            courses[code].prerequisites.set([courses[p] for p in prereqs])

        for code, kind, group, day, start, end, room, instructor in SECTIONS:
            Section.objects.update_or_create(
                term=current, course=courses[code], kind=kind, group=group,
                defaults={"day": day, "start": T(start), "end": T(end),
                          "room": room, "instructor": instructor, "capacity": 40})

        advisor = self._user("advisor1", "Ahmed", "Hassan", User.Role.ADVISOR)
        good = self._user("student1", "Mona", "Ali", User.Role.STUDENT)
        weak = self._user("student2", "Youssef", "Kamal", User.Role.STUDENT)
        StudentProfile.objects.update_or_create(user=good, defaults={
            "student_id": "S2026001", "major": "Information Systems",
            "level": 2, "gpa": 3.20, "advisor": advisor})
        StudentProfile.objects.update_or_create(user=weak, defaults={
            "student_id": "S2026002", "major": "Computer Science",
            "level": 2, "gpa": 1.80, "advisor": advisor})
        for code, grade in [("CS101", "A"), ("MATH101", "B+"), ("IS101", "A-")]:
            self._grade(good, courses[code], past, grade, "PASSED")
        self._grade(weak, courses["CS101"], past, "C", "PASSED")
        self._grade(weak, courses["MATH101"], past, "F", "FAILED")

        self.stdout.write(self.style.SUCCESS(
            f"Done: {Course.objects.count()} courses, "
            f"{Section.objects.filter(term=current).count()} sections, "
            f"{User.objects.count()} users."))

    def _user(self, username, first, last, role):
        user, _ = User.objects.get_or_create(
            username=username,
            defaults={"first_name": first, "last_name": last, "role": role,
                      "email": f"{username}@example.com"})
        return user

    def _grade(self, student, course, term, grade, status):
        Enrollment.objects.update_or_create(
            student=student, course=course, term=term,
            defaults={"grade": grade, "status": status})
