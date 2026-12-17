from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('common', '0023_site_feedback'),
    ]

    operations = [
        migrations.CreateModel(
            name='VisitObservation',
            fields=[
                ('id', models.CharField(max_length=32, primary_key=True, serialize=False)),
                ('date', models.DateField(db_index=True)),
                ('visible', models.BooleanField(default=False)),
                ('map_agent', models.CharField(max_length=32, null=True)),
                ('map_address', models.CharField(max_length=32, null=True)),
                ('map_filters', models.CharField(max_length=32, null=True)),
            ],
        ),
    ]
