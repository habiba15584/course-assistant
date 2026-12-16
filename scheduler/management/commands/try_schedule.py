from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from catalog.models import Term
from scheduler.services import (Preferences, credit_limit, eligible_courses,
                                generate_schedules)


class Command(BaseCommand):
    help = "Try the scheduler: python manage.py try_schedule student1 CS201 MATH201"

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("courses", nargs="*")
        parser.add_argument("--off", nargs="*", default=[], help="Days off, e.g. THU")
        parser.add_argument("--prefer", default="any", choices=["any", "morning", "evening"])

    def handle(self, *args, **opts):
        try:
            student = User.objects.get(username=opts["username"])
        except User.DoesNotExist:
            raise CommandError("No user with that username.")
        term = Term.objects.filter(is_current=True).first()

        self.stdout.write(f"\n{student} - credit limit {credit_limit(student)} - {term}\n")
        self.stdout.write("Eligibility:")
        for row in eligible_courses(student, term):
            mark = "OK " if row["eligible"] else "NO "
            missing = ", ".join(m.code for m in row["missing"])
            self.stdout.write(f"  {mark} {row['course'].code:8} {row['reason']} {missing}")

        if not opts["courses"]:
            return
        prefs = Preferences(days_off=opts["off"], prefer=opts["prefer"])
        result = generate_schedules(student, term, opts["courses"], prefs)
        for err in result["errors"]:
            self.stdout.write(self.style.ERROR(f"\n  ! {err}"))
        for i, opt in enumerate(result["options"], 1):
            self.stdout.write(self.style.SUCCESS(
                f"\nOption {i}  (score {opt['score']}, days: {', '.join(opt['days'])})"))
            for s in opt["sections"]:
                self.stdout.write(f"   {s}")