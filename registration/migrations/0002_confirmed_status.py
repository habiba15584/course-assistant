from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("registration", "0001_initial")]
    operations = [migrations.AlterField(model_name="plan", name="status", field=models.CharField(choices=[("DRAFT", "Draft"), ("SUBMITTED", "Submitted"), ("APPROVED", "Approved"), ("REJECTED", "Rejected"), ("CONFIRMED", "Confirmed")], default="DRAFT", max_length=10))]
