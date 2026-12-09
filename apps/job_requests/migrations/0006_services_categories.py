from django.db import migrations

# The SERVICES list on the office's IT Solutions Form becomes the request categories. The four starter categories
# from 0002 are deactivated, not deleted: older requests keep them.
SERVICES = [
    'Video Conferencing', 'Software/App Installation', 'PC Repair', 'Printer Repair', 'LED Operation/Set-up',
    'Update/Revision of Existing System', 'Website Update', 'Portal/Webpage Creation',
    'Network Installation/Troubleshooting',
]
STARTERS = ['Hardware repair', 'Network', 'Software installation', 'Other']


def forward(apps, schema_editor):
    RequestCategory = apps.get_model('job_requests', 'RequestCategory')
    for name in SERVICES:
        RequestCategory.objects.update_or_create(name=name, defaults={'is_active': True})
    RequestCategory.objects.filter(name__in=STARTERS).update(is_active=False)


def backward(apps, schema_editor):
    apps.get_model('job_requests', 'RequestCategory').objects.filter(name__in=STARTERS).update(is_active=True)


class Migration(migrations.Migration):
    dependencies = [('job_requests', '0005_it_solutions_form_fields')]
    operations = [migrations.RunPython(forward, backward)]
