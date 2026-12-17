from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('accounts', '0001_initial')]
    operations = [
        migrations.AddField(model_name='studentprofile', name='face_label',
                            field=models.CharField(max_length=150, blank=True, null=True, unique=True, help_text='Exact class label in the consented face model. Leave blank until assigned by an administrator.')),
    ]
