# Regenerates docs/ICT-Job-Request-System-Workflow-Diagrams.pdf: python docs/make_workflow_diagrams.py .
# Needs reportlab on the PC that builds it (pip install reportlab); it is not an app dependency.
# The steps follow RULES in apps/job_requests/services.py: update both together.
import sys
from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

ROOT = Path(sys.argv[1])
OUT = ROOT / 'docs' / 'ICT-Job-Request-System-Workflow-Diagrams.pdf'
for name, file in (('Body', 'segoeui'), ('Semi', 'seguisb'), ('Bold', 'segoeuib')):
    pdfmetrics.registerFont(TTFont(name, f'C:/Windows/Fonts/{file}.ttf'))
pdfmetrics.registerFontFamily('Body', normal='Body', bold='Semi', italic='Body', boldItalic='Semi')

hexc = colors.HexColor
BRAND, SOFT, INK, MUTED, LINE = map(hexc, ('#1E6B34', '#E6F2E9', '#1F2933', '#5B6670', '#D5DBD7'))
# Role colours (box outline, fill) and the app's own status colours (text, background).
ROLE = {'desk': (BRAND, hexc('#F3F9F5')), 'it': (hexc('#1E40AF'), hexc('#F2F6FE')), 'admin': (hexc('#9A3412'), hexc('#FFF8F1'))}
ROLE_NAME = {'desk': 'Front desk', 'it': 'IT personnel', 'admin': 'Admin'}
STATUS = {'For assignment': ('#92400E', '#FEF3C7'), 'Assigned': ('#5B21B6', '#EDE9FE'), 'In progress': ('#0E7490', '#CFFAFE'),
          'For recommendation': ('#9A3412', '#FFEDD5'), 'Completed': ('#166534', '#DCFCE7'),
          'Disapproved': ('#991B1B', '#FEE2E2'), 'Closed unresolved': ('#E2E8F0', '#334155')}
FINAL = {'Completed', 'Disapproved', 'Closed unresolved'}
W, H = landscape(A4)
PW, PH = W / mm, H / mm   # everything below is in mm from the top left corner
M = 14

c = canvas.Canvas(str(OUT), pagesize=(W, H))
c.setTitle('ICT Job Request System: Workflow Diagrams')
c.setAuthor('ICT Unit, Mountain Province State University')


def text(x, y, w, h, s, size=8.6, color=INK, font='Body', align=TA_CENTER):
    """Text centred vertically in a box; fails loudly when it doesn't fit."""
    p = Paragraph(s, ParagraphStyle('t', fontName=font, fontSize=size, leading=size * 1.24, textColor=color, alignment=align))
    _, ph = p.wrap(w * mm, 999)
    assert ph <= h * mm + 1, f'text too tall: {s}'
    p.drawOn(c, x * mm, H - (y + h / 2) * mm - ph / 2)


def rect(x, y, w, h, fill, stroke, r=2, dash=False, lw=1):
    c.setFillColor(fill)
    c.setStrokeColor(stroke)
    c.setLineWidth(lw)
    c.setDash([3, 2] if dash else [])
    c.roundRect(x * mm, H - (y + h) * mm, w * mm, h * mm, r * mm, fill=1, stroke=1)
    c.setDash([])


class Node:
    """A box centred on (x, y); .l .r .t .b are the points arrows attach to."""
    def __init__(self, x, y, w, h):
        self.l, self.r, self.t, self.b = (x - w / 2, y), (x + w / 2, y), (x, y - h / 2), (x, y + h / 2)


def step(role, x, y, s, w=32, h=17, paper=False):
    stroke, fill = ROLE[role]
    rect(x - w / 2, y - h / 2, w, h, colors.white if paper else fill, stroke, dash=paper)
    text(x - w / 2 + 1.5, y - h / 2, w - 3, h, s)
    return Node(x, y, w, h)


def status(name, x, y, w=32, h=10):
    fg, bg = map(hexc, STATUS[name])
    rect(x - w / 2, y - h / 2, w, h, bg, fg if name != 'Closed unresolved' else bg, r=h / 2, lw=1.8 if name in FINAL else 0.6)
    text(x - w / 2, y - h / 2, w, h, name, 8.8, fg, 'Semi')
    return Node(x, y, w, h)


def ask(x, y, s, w=34, h=25):
    c.setFillColor(colors.white)
    c.setStrokeColor(INK)
    c.setLineWidth(1)
    p = c.beginPath()
    p.moveTo((x - w / 2) * mm, H - y * mm)
    for px, py in ((x, y - h / 2), (x + w / 2, y), (x, y + h / 2)):
        p.lineTo(px * mm, H - py * mm)
    p.close()
    c.drawPath(p, fill=1, stroke=1)
    text(x - w * .32, y - h / 2, w * .64, h, s, 8.2, font='Semi')
    return Node(x, y, w, h)


def arrow(*pts, label=None, at=None, color=MUTED):
    c.setStrokeColor(color)
    c.setFillColor(color)
    c.setLineWidth(1.1)
    p = c.beginPath()
    p.moveTo(pts[0][0] * mm, H - pts[0][1] * mm)
    for x, y in pts[1:]:
        p.lineTo(x * mm, H - y * mm)
    c.drawPath(p)
    (x0, y0), (x, y) = pts[-2:]
    dx, dy = (x > x0) - (x < x0), (y > y0) - (y < y0)
    h = c.beginPath()
    h.moveTo(x * mm, H - y * mm)
    for s in (1, -1):
        h.lineTo((x - dx * 2.4 + dy * s * 1.2) * mm, H - (y - dy * 2.4 + dx * s * 1.2) * mm)
    h.close()
    c.drawPath(h, fill=1, stroke=0)
    if label:
        lx, ly = at
        tw = pdfmetrics.stringWidth(label, 'Semi', 8) / mm
        c.setFillColor(colors.white)
        c.rect((lx - tw / 2 - .8) * mm, H - (ly + 2) * mm, (tw + 1.6) * mm, 4 * mm, fill=1, stroke=0)
        c.setFillColor(INK)
        c.setFont('Semi', 8)
        c.drawCentredString(lx * mm, H - (ly + 1) * mm, label)


def card(x, y, w, h, title, items, color=BRAND):
    rect(x, y, w, h, colors.white, LINE)
    text(x + 4, y + 2.5, w - 8, 6, title, 10, color, 'Semi', 0)
    style = ParagraphStyle('c', fontName='Body', fontSize=8.8, leading=12, textColor=INK, leftIndent=9, bulletIndent=0)
    top = H - (y + 9.5) * mm
    for i in items:
        p = Paragraph(i, style, bulletText='•')
        top -= p.wrap((w - 8) * mm, 999)[1] + 1.5
        p.drawOn(c, (x + 4) * mm, top)
    assert top >= H - (y + h - 1) * mm, f'card too small: {title}'


def page(title, subtitle, n, roles):
    c.setFillColor(BRAND)
    c.rect(0, H - 25 * mm, W, 25 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.roundRect((PW - M - 23) * mm, H - 20 * mm, 23 * mm, 15 * mm, 2 * mm, fill=1, stroke=0)
    c.drawImage(str(ROOT / 'frontend/public/ict-logo.png'), (PW - M - 22) * mm, H - 19 * mm, 21 * mm, 13 * mm,
                mask='auto', preserveAspectRatio=True)
    c.setFont('Bold', 18)
    c.drawString(M * mm, H - 12.5 * mm, title)
    c.setFont('Body', 10)
    c.drawString(M * mm, H - 19.5 * mm, subtitle)
    c.bookmarkPage(str(n))
    c.addOutlineEntry(title, str(n))
    # legend
    y, x = PH - 13, M
    c.setStrokeColor(LINE)
    c.setLineWidth(.6)
    c.line(M * mm, H - (y - 5) * mm, (PW - M) * mm, H - (y - 5) * mm)

    def entry(draw, label):
        nonlocal x
        draw(x)
        c.setFillColor(MUTED)
        c.setFont('Body', 8)
        c.drawString((x + 10) * mm, H - (y + 1) * mm, label)
        x += 10 + pdfmetrics.stringWidth(label, 'Body', 8) / mm + 6
    for r in roles:
        entry(lambda x, r=r: rect(x, y - 2, 8, 4, ROLE[r][1], ROLE[r][0], r=1), f'{ROLE_NAME[r]} step')
    entry(lambda x: rect(x, y - 2, 8, 4, colors.white, MUTED, r=1, dash=True), 'On paper or by hand, outside the system')
    entry(lambda x: rect(x, y - 2, 8, 4, hexc('#EDE9FE'), hexc('#5B21B6'), r=2, lw=.6), 'Request status')
    entry(lambda x: rect(x, y - 2, 8, 4, hexc('#DCFCE7'), hexc('#166534'), r=2, lw=1.8), 'Final status, can’t be changed')
    c.setFillColor(MUTED)
    c.setFont('Body', 8)
    c.drawString(M * mm, 5 * mm, f'ICT Job Request Processing and Monitoring System, {date.today():%B %d, %Y}')
    c.drawRightString((PW - M) * mm, 5 * mm, f'Page {n} of 4')


# --- 1. Overview: one lane per role, with the request status in between --------------------------------------------
page('How the three roles work together', 'One job request from start to finish. Each row shows who does the step.', 1, ('admin', 'desk', 'it'))
X = [66, 114, 162, 210, 258]
lanes = [('admin', 'Admin', 31, 35), (None, 'Request<br/>status', 66, 31), ('desk', 'Front desk', 97, 43), ('it', 'IT personnel<br/><font name="Body" size="7.6">view only</font>', 140, 47)]
for role, name, y, h in lanes:
    rect(M, y, PW - 2 * M, h, colors.white, LINE, r=0, lw=.6)
    fg, bg = ROLE.get(role, (MUTED, hexc('#F3F5F4')))
    rect(M, y, 26, h, bg, LINE, r=0, lw=.6)
    text(M, y, 26, h, name, 10, fg, 'Semi')
ya, ys, yd, yi = 48, 81, 118, 163
BW, BH = 38, 22
encode = step('desk', X[0], yd, '<b>Encode request</b><br/>The system gives it a control number', BW, BH)
assign = step('desk', X[1], yd, '<b>Assign personnel</b><br/>One or more IT personnel', BW, BH)
start = step('desk', X[2], yd, '<b>Print form</b>, hand it over, then <b>Start job</b>', BW, BH)
update = step('desk', X[3], yd, '<b>Update form</b><br/>Enter what the returned form says', BW, BH)
after = step('desk', X[4], yd, '<b>Resume job</b>: back to Assigned<br/><b>Finished</b>: to Completed', BW, BH)
fa, asg, ip, done, rec = (status(n, X[i], ys, BW) for i, n in enumerate(('For assignment', 'Assigned', 'In progress', 'Completed', 'For recommendation')))
sees = step('it', X[1], yi, 'Sees the job under <b>My jobs</b>', BW, BH)
gets = step('it', X[2], yi, 'Receives the printed form', BW, BH, paper=True)
works = step('it', X[3], yi, 'Does the work, fills in the form and returns it', BW, BH, paper=True)
dis = step('admin', X[0], ya, '<b>Disapprove</b><br/>Reason required', BW, 17)
disd = status('Disapproved', X[1], ya, BW)
close = step('admin', X[4], ya, '<b>Close unresolved</b><br/>Reason required', BW, 17)
closed = status('Closed unresolved', X[3], ya, BW)
arrow(update.t, done.b, label='Job done', at=(X[3], 94))
for a, b in ((encode, fa), (assign, asg), (start, ip)):
    arrow(a.t, b.b)
for a, b, i in ((fa, assign, 0), (asg, start, 1)):
    g = (X[i] + X[i + 1]) / 2
    arrow(a.r, (g, ys), (g, yd), b.l)
arrow(assign.b, sees.t)
arrow(start.b, gets.t)
arrow(sees.r, gets.l)
arrow(gets.r, works.l)
arrow(works.t, update.b)
g = (X[3] + X[4]) / 2
arrow(update.r, (g, yd), (g, ys), rec.l, label='Can’t finish yet', at=(g, 94))
arrow(rec.b, after.t)
arrow(fa.t, dis.b)
arrow(dis.r, disd.l)
arrow(rec.t, close.b)
arrow(close.l, closed.r)
arrow(ip.t, (X[2], ya), disd.r, label='by the front desk', at=(X[2], 60))
c.showPage()

# --- 2. Admin ------------------------------------------------------------------------------------------------------
page('Admin workflow', 'Stops requests that can’t go ahead, and looks after accounts, setup and records.', 2, ('admin', 'desk'))
y1, y2 = 56, 105
home = step('admin', 33, (y1 + y2) / 2, '<b>Signs in</b> and checks the dashboard', 34, 20)
for y, st, q, yes, act, end in (
        (y1, 'For assignment', 'Should ICT do this job?', 'Nothing to do: the front desk assigns personnel', '<b>Disapprove</b><br/>Reason required', 'Disapproved'),
        (y2, 'For recommendation', 'Can the job still go ahead?', 'Nothing to do: the front desk resumes or finishes it', '<b>Close unresolved</b><br/>Reason required', 'Closed unresolved')):
    s = status(st, 91, y, 38)
    d = ask(145, y, q, 42, 30)
    a = step('admin', 200, y, act, 38, 17)
    f = status(end, 258, y, 38)
    ok = step('desk', 200, y + 21, yes, 50, 13)
    arrow(home.r, (61, (y1 + y2) / 2), (61, y), s.l)
    arrow(s.r, d.l)
    arrow(d.r, a.l, label='No', at=(173, y - 3))
    arrow(a.r, f.l)
    arrow(d.b, (145, y + 21), ok.l, label='Yes', at=(155, y + 21))
cw, cy, ch = (PW - 2 * M - 12) / 3, 143, 38
O = ROLE['admin'][0]
card(M, cy, cw, ch, 'Setup', ['<b>Users</b>: add, edit, deactivate (never delete)', '<b>Offices</b>: the units that send requests', '<b>Services</b>: the kinds of ICT work offered', '<b>Settings</b>: office details and the ICT Director’s name on the printed form'], O)
card(M + cw + 6, cy, cw, ch, 'Monitoring', ['<b>Dashboard</b>: queues, request flow, team', '<b>Reports</b>: view, print and export to Excel', '<b>Activity log</b>: who did what and when', '<b>Job board</b>: live view for the big screen'], O)
card(M + 2 * (cw + 6), cy, cw, ch, 'Good to know', ['Can edit the details of any open request', 'Doesn’t encode, assign, start or print jobs: the front desk does', 'Can’t deactivate their own account or change their own role'], O)
c.showPage()

# --- 3. Front desk -------------------------------------------------------------------------------------------------
page('Front desk workflow', 'Encodes every request and moves it forward, from the first entry to the returned form.', 3, ('desk', 'admin'))
cx = [M + 16 + i * (PW - 2 * M - 32) / 6 for i in range(7)]
r0, r1, r2, r3 = 39, 65, 107, 147
BW = 32
e = step('desk', cx[0], r1, '<b>Encode request</b> from the client', BW)
fa = status('For assignment', cx[1], r1, BW)
a = step('desk', cx[2], r1, '<b>Assign personnel</b><br/>One or more', BW)
asg = status('Assigned', cx[3], r1, BW)
pr = step('desk', cx[4], r1, '<b>Print form</b> and hand it to IT', BW)
st = step('desk', cx[5], r1, '<b>Start job</b>', BW)
ip = status('In progress', cx[6], r1, BW)
for p, q in zip((e, fa, a, asg, pr, st), (fa, a, asg, pr, st, ip)):
    arrow(p.r, q.l)
ad = step('admin', cx[2], r0, '<b>Disapprove</b><br/>by the admin', BW, 13)
dd = status('Disapproved', cx[3], r0, BW)
fd = step('desk', cx[5], r0, '<b>Disapprove</b><br/>Reason required', BW, 13)
arrow(fa.t, (cx[1], r0), ad.l)
arrow(ad.r, dd.l)
arrow(ip.t, (cx[6], r0), fd.r, label='Must stop', at=(cx[6], 49))
arrow(fd.l, dd.r)
wk = step('it', cx[6], r2, 'IT personnel do the work and return the form', BW, 20, paper=True)
up = step('desk', cx[5], r2, '<b>Update form</b><br/>Work, findings and dates', BW, 20)
q = ask(cx[4], r2, 'Is the job done?', 34, 26)
dn = status('Completed', cx[3], r2, BW)
arrow(ip.b, wk.t)
arrow(wk.l, up.r)
arrow(up.l, q.r)
arrow(q.l, dn.r, label='Yes', at=((q.l[0] + dn.r[0]) / 2, r2 - 3.5))
rec = status('For recommendation', cx[4], r3, 34)
arrow(q.b, rec.t, label='No, e.g. a part is needed', at=(cx[4], 130))
fin = step('desk', cx[3], r3, '<b>Finished</b><br/>Remarks required', BW)
arrow(rec.l, fin.r)
arrow(fin.t, dn.b, label='No new visit needed', at=(cx[3], 125))
res = step('desk', cx[2], r3, '<b>Resume job</b><br/>Part arrived, assign again', BW)
arrow(rec.b, (cx[4], 165), (cx[2], 165), res.b)
arrow(res.t, (cx[2], 85), (cx[3], 85), asg.b, label='New assignment cycle', at=(cx[2], 98))
cl = step('admin', cx[5], r3, '<b>Close unresolved</b><br/>by the admin', BW)
arrow(rec.r, cl.l)
arrow(cl.r, status('Closed unresolved', cx[6], r3, BW).l)
card(M, 84, 68, 41, 'Along the way', ['<b>Edit details</b> while a request is open', '<b>Change personnel</b> while Assigned or In progress, then reprint the form', '<b>Print again</b> when needed (each print is logged)'])
card(M, 131, 68, 29, 'Also does', ['<b>Reports</b>: view, print, export to Excel', '<b>Job board</b> and its big screen link', '<b>Dashboard</b>: what is waiting today'])
text(M, 173, PW - 2 * M, 12, 'Requests are handled first come, first served. Every status change is recorded with the date, the time and the person who made it.', 9.2, MUTED)
c.showPage()

# --- 4. IT personnel -----------------------------------------------------------------------------------------------
page('IT personnel workflow', 'Views assigned jobs, does the work and hands in the paper form. The front desk updates the system.', 4, ('it', 'desk'))
cx = [M + 18 + i * (PW - 2 * M - 36) / 5 for i in range(6)]
r1, r2 = 50, 101
BW, BH = 36, 20
a = step('desk', cx[0], r1, 'Front desk <b>assigns the job</b>', BW, BH)
s1 = status('Assigned', cx[1], r1, BW)
s = step('it', cx[2], r1, 'Opens <b>My jobs</b> and reads the details', BW, BH)
g = step('it', cx[3], r1, 'Receives the printed form from the front desk', BW, BH, paper=True)
s2 = status('In progress', cx[4], r1, BW)
w = step('it', cx[5], r1, 'Does the work', BW, BH, paper=True)
for p, n in zip((a, s1, s, g, s2), (s1, s, g, s2, w)):
    arrow(p.r, n.l)
q = ask(cx[5], r2, 'Is the job done?', 36, 28)
arrow(w.b, q.t)
y = step('it', cx[4], 88, 'Writes the <b>work performed</b> and <b>findings</b> on the form', BW, 20, paper=True)
n = step('it', cx[4], 114, 'Writes the same, plus a <b>recommendation</b>', BW, 20, paper=True)
gx = (q.l[0] + y.r[0]) / 2
arrow(q.l, (gx, r2), (gx, 88), y.r, label='Yes', at=(gx, 94))
arrow(q.l, (gx, r2), (gx, 114), n.r, label='No', at=(gx, 108))
h = step('it', cx[3], r2, 'Returns the form to the front desk', BW, BH, paper=True)
gx = (y.l[0] + h.r[0]) / 2
arrow(y.l, (gx, 88), (gx, r2), h.r)
arrow(n.l, (gx, 114), (gx, r2), h.r)
u = step('desk', cx[2], r2, 'Front desk <b>updates the form</b> in the system', BW, BH)
arrow(h.l, u.r)
dn = status('Completed', cx[1], 88, BW)
rc = status('For recommendation', cx[1], 114, BW)
gx = (u.l[0] + dn.r[0]) / 2
arrow(u.l, (gx, r2), (gx, 88), dn.r)
arrow(u.l, (gx, r2), (gx, 114), rc.r)
arrow(rc.l, (cx[0], 114), a.b, label='Part arrived: assigned again', at=(cx[0] + 4, 76))
# monthly report
c.setFillColor(ROLE['it'][0])
c.setFont('Semi', 11)
c.drawString(M * mm, H - 137 * mm, 'Every month: accomplishment report')
mx = [M + 22 + i * 47.5 for i in range(4)]
m = [step('it', mx[0], 151, 'Opens <b>Reports</b> and picks the month', 40, 17),
     step('it', mx[1], 151, 'The system fills in the jobs from returned forms', 40, 17),
     step('it', mx[2], 151, 'Checks and edits the blanks', 40, 17),
     step('it', mx[3], 151, '<b>Download PDF</b>, print and sign', 40, 17)]
for p, k in zip(m, m[1:]):
    arrow(p.r, k.l)
text(M, 164, 187, 18, 'A job marked For recommendation can also end without a new visit: the front desk marks it Completed, or the admin closes it as unresolved. When it is assigned again, it may go to someone else.', 9.2, MUTED, align=0)
card(206, 131, PW - M - 206, 54, 'Good to know', ['View only: can’t change a status', 'Sees only their own jobs, not other IT personnel’s', 'If the front desk disapproves a job in progress, stop the work', 'Dashboard shows their own performance, never a colleague’s', 'A job can have several IT personnel'], ROLE['it'][0])
c.showPage()
c.save()
print(OUT)
