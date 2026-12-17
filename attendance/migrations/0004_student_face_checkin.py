from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('attendance', '0003_self_checkin')]
    operations = [
        migrations.AlterField(model_name='registrationverification', name='method',
                              field=models.CharField(max_length=6, choices=[('FACE', 'Face-assisted (staff confirmed)'), ('MANUAL', 'Manual ID check'), ('SELF', 'Student self check-in'), ('SFACE', 'Student face check-in (demo)')])),
    ]
