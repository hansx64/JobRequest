"""One report document feeds the screen previews, the printable PDF page and the Excel workbook, so they always match.

A sheet is {'name', 'columns': [(label, kind)], 'rows': [[...]], 'total': [...] or None}.
kind tells every renderer how to show a value: text, long (wrapped text), int, hours, datetime.
"""
import io
from datetime import time

from django.conf import settings
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from apps.job_requests.models import SystemSetting
from apps.job_requests.views import SETTINGS

from .metrics import build_report, hours, personnel_names

NOTES = [
    'Completion time runs from encoding to completion and leaves out time spent waiting for parts (For recommendation).',
    'Wait for assignment runs from encoding to the first assignment of IT personnel.',
    'Past job requests added from paper forms count in the totals but not in the average times.',
    'In the summary, a request with several services or IT personnel counts once under each.',
]


def services_text(job):
    """The services as one text; "Other" shows what was typed for it. Also used by the accomplishment report."""
    return ', '.join(f'Other: {job.other_service}' if c.name.strip().lower() == 'other' and job.other_service else c.name
                     for c in job.categories.all())


def _equipment(job):
    parts = [job.equipment_type, job.equipment_brand_model,
             job.serial_no and f'S/N {job.serial_no}', job.property_no and f'Prop. {job.property_no}']
    return ', '.join(p for p in parts if p)


def report_document(user, date_from, date_to, group_by, jobs):
    report = build_report(jobs, group_by)
    saved = dict(SystemSetting.objects.filter(key__in=SETTINGS).values_list('key', 'value'))
    t = report['totals']
    summary_row = lambda label, r: [label, r['total'], r['open'], r['completed'], r['closed_other'],  # noqa: E731
                                    r['avg_assignment_wait_hours'], r['avg_active_hours']]
    local = lambda dt: timezone.localtime(dt).replace(tzinfo=None) if dt else None  # noqa: E731
    return {
        'title': 'Job Request Report',
        'organization': saved.get('organization_name', SETTINGS['organization_name']),
        'office': saved.get('office_name', SETTINGS['office_name']),
        'date_from': date_from, 'date_to': date_to, 'group_by': group_by, 'group_label': report['group_label'],
        'generated_at': local(timezone.now()), 'generated_by': user.full_name or user.username,
        'totals': t, 'notes': NOTES,
        'sheets': [
            {'name': 'Summary',
             'columns': [(report['group_label'], 'text'), ('Total', 'int'), ('Open', 'int'), ('Completed', 'int'),
                         ('Disapproved or unresolved', 'int'), ('Avg wait for assignment (h)', 'hours'),
                         ('Avg completion time (h)', 'hours')],
             'rows': [summary_row(r['label'], r) for r in report['rows']],
             'total': summary_row('All requests', t)},
            {'name': 'Requests',
             'columns': [('Control no.', 'text'), ('Date requested', 'datetime'), ('Client', 'text'),
                         ('Position', 'text'), ('Office', 'text'), ('Services', 'text'), ('Details', 'long'),
                         ('Equipment', 'text'), ('IT personnel', 'text'), ('Status', 'text'),
                         ('Date finished', 'datetime'), ('Wait for assignment (h)', 'hours'), ('Completion time (h)', 'hours')],
             'rows': [[j.tracking_no, local(j.created_at), j.client_name, j.client_position, j.department.name,
                       services_text(j), j.description, _equipment(j), ', '.join(personnel_names(j)),
                       j.get_status_display(), local(j.closed_at), hours(j._t['assignment_wait']), hours(j._t['active'])]
                      for j in jobs],
             'total': None},
        ],
    }


BRAND = '1E6B34'
HEADER = settings.BASE_DIR / 'frontend' / 'public' / 'mpsu-header.jpg'  # the same banner as on screen (1655 x 192)
HEADER_W, HEADER_H = 760, 88  # px in the sheet, same proportions


class HeaderImage(Image):
    """openpyxl needs Pillow to read pictures; the JPEG's bytes and size are known, so skip it.
    shortcut: only for this one known JPEG; use openpyxl's Image (and add Pillow) for arbitrary pictures."""

    def __init__(self, data):
        self.ref, self.format, self.width, self.height = data, 'jpeg', HEADER_W, HEADER_H

    def _data(self):
        return self.ref


FORMATS = {'hours': '0.0', 'datetime': 'mmm d, yyyy h:mm AM/PM', 'int': '0'}
WIDTHS = {'long': 48, 'datetime': 20}
THIN = Side(style='thin', color='C9C9CF')


def _clean(value):
    """Pasted text can hold invisible control characters (e.g. Word's line break) that an Excel file can't store."""
    return ILLEGAL_CHARACTERS_RE.sub(' ', value) if isinstance(value, str) else value


def workbook_bytes(doc):
    wb = Workbook()
    wb.remove(wb.active)
    banner = HEADER.read_bytes()
    heading = [doc['title'], ' · '.join(x for x in (doc['organization'], doc['office']) if x),
               f"Job requests received {doc['date_from']:%b %d, %Y} to {doc['date_to']:%b %d, %Y}, "
               f"grouped by {doc['group_label'].lower()}",
               f"Generated {doc['generated_at']:%b %d, %Y %I:%M %p} by {doc['generated_by']}"]
    for sheet in doc['sheets']:
        ws = wb.create_sheet(sheet['name'])
        kinds = [k for _, k in sheet['columns']]
        ws.add_image(HeaderImage(banner), 'A1')
        ws.row_dimensions[1].height = HEADER_H * 0.75 + 4  # points; the banner sits in row 1
        for i, line in enumerate(heading, 2):
            ws.cell(i, 1, _clean(line)).font = Font(bold=i == 2, size=14 if i == 2 else 10, color=None if i == 2 else '6E6E73')
        top = len(heading) + 3
        for c, (label, kind) in enumerate(sheet['columns'], 1):
            cell = ws.cell(top, c, label)
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor=BRAND)
            cell.alignment = Alignment(vertical='center', wrap_text=True, horizontal='left' if kind in ('text', 'long') else 'right')
        body = sheet['rows'] + ([sheet['total']] if sheet['total'] else [])
        for r, values in enumerate(body, top + 1):
            for c, (value, kind) in enumerate(zip(values, kinds), 1):
                value = _clean(value)
                cell = ws.cell(r, c, value)
                if isinstance(value, str) and value.startswith('='):  # typed text must never run as a formula
                    cell.data_type = 's'
                cell.number_format = FORMATS.get(kind, 'General')
                if kind == 'datetime' and value and value.time() == time.min:  # past request: only the date is known
                    cell.number_format = 'mmm d, yyyy'
                cell.alignment = Alignment(vertical='top', wrap_text=kind == 'long')
                cell.border = Border(bottom=THIN)
        if sheet['total']:
            for cell in ws[top + len(body)]:
                cell.font = Font(bold=True)
                cell.fill = PatternFill('solid', fgColor='E6F2E9')
                cell.border = Border(top=Side(style='thin', color=BRAND), bottom=Side(style='thin', color=BRAND))
        for c, (label, kind) in enumerate(sheet['columns'], 1):
            longest = max([len(str(v[c - 1] or '')) for v in body] + [len(label)])
            ws.column_dimensions[get_column_letter(c)].width = WIDTHS.get(kind, max(10, min(32, longest + 2)))
        ws.row_dimensions[top].height = 32
        ws.freeze_panes = ws.cell(top + 1, 2)
        if not sheet['total'] and body:
            ws.auto_filter.ref = f'A{top}:{get_column_letter(len(kinds))}{top + len(body)}'
        if sheet['total']:
            for i, note in enumerate(doc['notes'], top + len(body) + 2):
                ws.cell(i, 1, note).font = Font(italic=True, size=9, color='6E6E73')
        ws.page_setup.orientation = 'landscape'
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.print_title_rows = f'{top}:{top}'
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
