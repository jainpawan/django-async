from django.db import migrations, models
from django.utils import timezone


class Migration(migrations.Migration):

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='Group',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reference', models.CharField(max_length=100)),
                ('description', models.TextField(blank=True, null=True)),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('final', models.ForeignKey(blank=True, null=True, on_delete=models.CASCADE, related_name='ends', to='django_async.Job')),
            ],
            options={
                'db_table': 'async_group',
            },
        ),
        migrations.CreateModel(
            name='JobArchive',
            fields=[
                ('job_id', models.IntegerField(primary_key=True, serialize=False)),
                ('name', models.CharField(max_length=100)),
                ('args', models.TextField()),
                ('kwargs', models.TextField()),
                ('meta', models.TextField()),
                ('result', models.TextField(blank=True)),
                ('priority', models.IntegerField()),
                ('identity', models.CharField(max_length=100, db_index=True)),
                ('added', models.DateTimeField(blank=True, null=True)),
                ('scheduled', models.DateTimeField(blank=True, null=True, help_text='If not set, will be executed ASAP')),
                ('started', models.DateTimeField(blank=True, null=True)),
                ('executed', models.DateTimeField(blank=True, null=True)),
                ('cancelled', models.DateTimeField(blank=True, null=True)),
                ('fairness', models.IntegerField(blank=True, null=True)),
            ],
            options={
                'db_table': 'async_jobarchive',
            },
        ),
        migrations.CreateModel(
            name='ErrorArchive',
            fields=[
                ('error_id', models.IntegerField(primary_key=True, serialize=False)),
                ('executed', models.DateTimeField(auto_now_add=True)),
                ('exception', models.TextField()),
                ('traceback', models.TextField()),
                ('job', models.ForeignKey(on_delete=models.CASCADE, related_name='errors', to='django_async.JobArchive')),
            ],
            options={
                'db_table': 'async_errorarchive',
            },
        ),
        migrations.CreateModel(
            name='Job',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100)),
                ('args', models.TextField()),
                ('kwargs', models.TextField()),
                ('meta', models.TextField()),
                ('result', models.TextField(blank=True)),
                ('priority', models.IntegerField()),
                ('identity', models.CharField(max_length=100, db_index=True)),
                ('added', models.DateTimeField(auto_now_add=True)),
                ('scheduled', models.DateTimeField(blank=True, null=True, help_text='If not set, will be executed ASAP')),
                ('started', models.DateTimeField(blank=True, null=True)),
                ('executed', models.DateTimeField(blank=True, null=True)),
                ('cancelled', models.DateTimeField(blank=True, null=True)),
                ('fairness', models.IntegerField(blank=True, default=-1, null=True)),
                ('group', models.ForeignKey(blank=True, null=True, on_delete=models.CASCADE, related_name='jobs', to='django_async.Group')),
            ],
            options={
                'db_table': 'async_job',
            },
        ),
        migrations.CreateModel(
            name='Error',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('executed', models.DateTimeField(auto_now_add=True)),
                ('exception', models.TextField()),
                ('traceback', models.TextField()),
                ('job', models.ForeignKey(on_delete=models.CASCADE, related_name='errors', to='django_async.Job')),
            ],
            options={
                'db_table': 'async_error',
            },
        ),
    ]
