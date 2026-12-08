from django.db import migrations

# Starting categories from the design doc; the admin can rename, add or deactivate them.
CATEGORIES = [
    ('Hardware repair', 'Desktops, laptops, printers and other equipment'),
    ('Network', 'Internet, LAN, Wi-Fi and cabling'),
    ('Software installation', 'Installing, updating or configuring software'),
    ('Other', 'Anything that does not fit another category'),
]


def seed(apps, schema_editor):
    RequestCategory = apps.get_model('job_requests', 'RequestCategory')
    for name, description in CATEGORIES:
        RequestCategory.objects.get_or_create(name=name, defaults={'description': description})


class Migration(migrations.Migration):
    dependencies = [('job_requests', '0001_initial')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
