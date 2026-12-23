from django.core.management.base import BaseCommand, CommandError
from registration.demo_reset import reset_current_registration, ResetError

class Command(BaseCommand):
    help = "Reset only current-term registration, keeping a private backup."

    def add_arguments(self, parser):
        parser.add_argument("--confirm", action="store_true")

    def handle(self, *args, **options):
        if not options["confirm"]:
            raise CommandError("Pass --confirm to confirm the current-term reset.")
        try:
            result = reset_current_registration()
        except ResetError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f"Reset complete: {result['plans']} plans, "
            f"{result['items']} schedule selections, {result['verifications']} registration confirmations. "
            f"Backup ID: {result['backup_id']}"))
