from django.conf import settings
from django.db import models


class AccomplishmentDraft(models.Model):
    """One person's edits to their accomplishment report for a month. Only they can read or change it."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    month = models.CharField(max_length=7)  # YYYY-MM
    form = models.JSONField()  # the page's form values, as AccomplishmentReport.jsx keeps them
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'accomplishment_drafts'
        constraints = [models.UniqueConstraint(fields=['user', 'month'], name='one_draft_per_user_month')]
