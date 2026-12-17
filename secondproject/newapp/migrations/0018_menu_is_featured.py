
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('newapp', '0017_order'),
    ]

    operations = [
        migrations.AddField(
            model_name='menu',
            name='is_featured',
            field=models.BooleanField(default=False),
        ),
    ]
