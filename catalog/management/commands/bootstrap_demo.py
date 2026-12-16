import os

from django.core.management import BaseCommand, CommandError, call_command
from django.db import transaction

from accounts.models import User
from catalog.models import Term


class Command(BaseCommand):
    help = "Initialize an empty hosted demo database with fictional accounts."

    @transaction.atomic
    def handle(self, *args, **options):
        if Term.objects.exists() or User.objects.exists():
            self.stdout.write("Database already initialized; leaving existing data unchanged.")
            return

        passwords = {
            "student1": os.environ.get("DEMO_STUDENT_PASSWORD", ""),
            "advisor1": os.environ.get("DEMO_ADVISOR_PASSWORD", ""),
            "demo_admin": os.environ.get("DEMO_ADMIN_PASSWORD", ""),
        }
        if any(len(p) < 12 for p in passwords.values()):
            raise CommandError("Configure unique demo passwords (at least 12 characters).")

        call_command("seed", verbosity=0)
        for username, first, last in [
            ("student1", "Demo", "Student"),
            ("student2", "Demo", "Student Two"),
            ("advisor1", "Demo", "Advisor"),
        ]:
            user = User.objects.get(username=username)
            user.first_name, user.last_name = first, last
            if username in passwords:
                user.set_password(passwords[username])
            else:
                user.set_unusable_password()
            user.save()

        User.objects.create_superuser(username="demo_admin", password=passwords["demo_admin"])
        self.stdout.write(self.style.SUCCESS("Demo accounts initialized. Passwords are in the hosting environment, not source code."))
