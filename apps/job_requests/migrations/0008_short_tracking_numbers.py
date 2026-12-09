import re

from django.db import migrations


def rename(apps, pattern, fmt):
    JobRequest = apps.get_model('job_requests', 'JobRequest')
    for job in JobRequest.objects.all():
        if m := re.fullmatch(pattern, job.tracking_no):
            job.tracking_no = fmt(*m.groups())
            job.save(update_fields=['tracking_no'])


def to_short(apps, schema_editor):
    """ICT-2026-0001 -> ICT26-0001, so old and new requests share one format."""
    rename(apps, r'ICT-(\d{2})(\d{2})-(\d+)', lambda century, yy, n: f'ICT{yy}-{n}')


def to_long(apps, schema_editor):
    rename(apps, r'ICT(\d{2})-(\d+)', lambda yy, n: f'ICT-20{yy}-{n}')


class Migration(migrations.Migration):
    dependencies = [('job_requests', '0007_request_many_services')]
    operations = [migrations.RunPython(to_short, to_long)]
