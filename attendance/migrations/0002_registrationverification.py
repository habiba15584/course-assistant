from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("attendance", "0001_initial"), ("registration", "0002_confirmed_status"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [migrations.CreateModel(name="RegistrationVerification", fields=[
        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
        ("verified_at", models.DateTimeField(auto_now_add=True)),
        ("method", models.CharField(choices=[("FACE", "Face-assisted (staff confirmed)"), ("MANUAL", "Manual ID check")], max_length=6)),
        ("confidence", models.FloatField(blank=True, null=True)),
        ("plan", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="verification", to="registration.plan")),
        ("verified_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="registration_verifications", to=settings.AUTH_USER_MODEL)),
    ])]
