from django.db import migrations, models


def copy_category(apps, schema_editor):
    """Every existing request keeps its one service as the first of its list."""
    JobRequest = apps.get_model('job_requests', 'JobRequest')
    for job in JobRequest.objects.only('id', 'category_id'):
        job.categories.add(job.category_id)


class Migration(migrations.Migration):
    # One-way: going back would need a single category per request again. Restore a backup instead.

    dependencies = [
        ('job_requests', '0006_services_categories'),
    ]

    operations = [
        migrations.AddField(
            model_name='jobrequest',
            name='categories',
            field=models.ManyToManyField(related_name='job_requests', to='job_requests.requestcategory'),
        ),
        migrations.RunPython(copy_category, migrations.RunPython.noop),
        migrations.RemoveField(model_name='jobrequest', name='category'),
    ]
