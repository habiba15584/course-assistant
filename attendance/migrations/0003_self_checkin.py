from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('attendance', '0002_registrationverification')]
    operations = [
        migrations.AlterField(model_name='registrationverification', name='method',
                              field=models.CharField(max_length=6, choices=[('FACE', 'Face-assisted (staff confirmed)'), ('MANUAL', 'Manual ID check'), ('SELF', 'Student self check-in')])),
    ]
