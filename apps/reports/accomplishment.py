"""The HR office's accomplishment report for contracted IT personnel (MPSU-HRM-F-030). The form itself is drawn by
frontend/src/pages/AccomplishmentReport.jsx; the server only supplies the daily accomplishments."""
from apps.job_requests.models import JobResult


def daily_accomplishments(user, year, month):
    """{day: [line, ...]} from the returned forms of jobs this person was on, by the date the work was performed."""
    results = (JobResult.objects
               .filter(date_performed__year=year, date_performed__month=month,
                       assignment__personnel__personnel=user, assignment__personnel__removed_at=None)
               .select_related('assignment__job_request__department')
               .prefetch_related('assignment__job_request__categories').order_by('date_performed', 'id').distinct())
    days = {}
    for r in results:
        job = r.assignment.job_request
        services = ', '.join([c.name for c in job.categories.all()] + ([job.other_service] if job.other_service else []))
        work = ' '.join(r.work_performed.split())  # one line: the form's cell has no room for paragraphs
        days.setdefault(r.date_performed.day, []).append(
            f'{services}: {job.client_name}, {job.department.name}. {work}')
    return days
