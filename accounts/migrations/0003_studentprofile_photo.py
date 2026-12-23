from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_studentprofile_face_label")]

    operations = [
        migrations.AddField(
            model_name="studentprofile",
            name="profile_photo",
            field=models.BinaryField(blank=True, default=bytes, editable=False),
        ),
        migrations.AddField(
            model_name="studentprofile",
            name="profile_photo_updated",
            field=models.DateTimeField(blank=True, editable=False, null=True),
        ),
    ]
