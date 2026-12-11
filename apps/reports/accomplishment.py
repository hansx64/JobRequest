"""The HR office's accomplishment report for contracted IT personnel (forms/AccomplishmentReportJO.docx).

Only the name, the position and the DAILY ACCOMPLISHMENTS column are filled; everything else stays as the
office's template has it, for the person to finish in Word. The .docx is edited as text so its layout,
header image and editing permissions survive untouched.
"""
import io
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from apps.job_requests.models import JobResult

TEMPLATE = Path(__file__).parent / 'forms' / 'AccomplishmentReportJO.docx'
UNDERLINE = '<w:u w:val="single"/>'


def daily_accomplishments(user, year, month):
    """{day: [line, ...]} from the returned forms of jobs this person was on, by the date the work was performed."""
    results = (JobResult.objects
               .filter(date_performed__year=year, date_performed__month=month,
                       assignment__personnel__personnel=user, assignment__personnel__removed_at=None)
               .select_related('assignment__job_request').order_by('date_performed', 'id').distinct())
    days = {}
    for r in results:
        job = r.assignment.job_request
        details = ' '.join(job.description.split())  # one line: the form's cell has no room for paragraphs
        days.setdefault(r.date_performed.day, []).append(f'{details} (requested by {job.client_name})')
    return days


def _fill_cell(cell, lines):
    """The cell holds one empty bullet paragraph: write the first line into it and repeat it for the rest."""
    para = re.search(r'<w:p[ >].*?</w:p>', cell, re.S).group(0)
    empty = re.sub(r'<w:r[ >].*?</w:r>', '', para, flags=re.S)  # some cells hold a run with a lone space
    style = re.search(r'<w:pPr>.*?<w:rPr>(.*?)</w:rPr>', empty, re.S).group(1)
    style = re.sub(r'<w:b(Cs)?/>', '', style)  # a few empty rows in the template are marked bold
    paras = []
    for i, line in enumerate(lines):
        p = empty if i == 0 else re.sub(r' w14:(paraId|textId)="[^"]*"', '', empty)  # ids must stay unique
        paras.append(p.replace('</w:p>', f'<w:r><w:rPr>{style}</w:rPr><w:t xml:space="preserve">{escape(line)}</w:t></w:r></w:p>'))
    return cell.replace(para, ''.join(paras))


def _fill_name_line(xml, name, position):
    """Name and Position share one paragraph of underscores: put the values over the first underscore runs."""
    start = xml.index('>Name: <')
    p0, p1 = xml.rfind('<w:p ', 0, start), xml.index('</w:p>', start)
    para = xml[p0:p1]
    if name:
        para = para.replace('</w:rPr><w:t xml:space="preserve">    _____________________________________</w:t>',
                            f'{UNDERLINE}</w:rPr><w:t xml:space="preserve">    {escape(name)}  </w:t>', 1)
    if position:
        para = para.replace('<w:t>_____________________________________</w:t>',
                            f'<w:t xml:space="preserve">{escape(position)}  </w:t>', 1)
    return xml[:p0] + para + xml[p1:]


def fill(name, position, days):
    """The filled .docx as bytes. days: {1..31: [line, ...]}."""
    src = zipfile.ZipFile(TEMPLATE)
    xml = src.read('word/document.xml').decode('utf-8')
    xml = _fill_name_line(xml, name, position)
    rows = re.findall(r'<w:tr[ >].*?</w:tr>', xml, re.S)  # row 0 is the header, then day 1..31
    for day, lines in days.items():
        row = rows[day]
        cell = re.findall(r'<w:tc>.*?</w:tc>', row, re.S)[-1]  # DAILY ACCOMPLISHMENTS is the last column
        xml = xml.replace(row, row.replace(cell, _fill_cell(cell, lines)), 1)
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            dst.writestr(item, xml.encode('utf-8') if item.filename == 'word/document.xml' else src.read(item))
    return out.getvalue()
