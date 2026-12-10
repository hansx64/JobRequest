import { ArrowLeft, Printer } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import api, { GENDER_LABELS, STATUS_LABELS, formatHours } from '../api'
import ActionDialog from '../components/RequestActions'

// The office's IT Solutions Form (MPSU-IT-Solutions-Form.docx), pre-filled. Sizes copy the file: long bond
// (8.5 x 13 in) landscape, the form on the left half, Bookman Old Style 9.5 pt.

// Short date and time so it fits the form's blanks, e.g. 12/09/2026, 9:54 AM.
const stamp = (iso) => (iso ? new Date(iso).toLocaleString('en-PH', { dateStyle: 'short', timeStyle: 'short' }) : '')

const SERVICES = [
  ['Video Conferencing', 'Update/Revision of Existing System'],
  ['Software/App Installation', 'Website Update'],
  ['PC Repair', 'Portal/Webpage Creation'],
  ['Printer Repair', 'Network Installation/Troubleshooting'],
  ['LED Operation/Set-up', null],
]

export default function JobOrderPrint() {
  const { id } = useParams()
  const [job, setJob] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [askStart, setAskStart] = useState(false)
  const navigate = useNavigate()

  useEffect(() => {
    api.get(`/requests/${id}/`).then((r) => setJob(r.data)).catch(() => setError('Couldn’t load the form.'))
  }, [id])

  const print = async () => {
    setBusy(true)
    setError('')
    try {
      const r = await api.post(`/requests/${id}/print/`) // every print is logged
      window.print() // blocks until the print window closes
      setJob(r.data)
      if (r.data.actions.includes('start')) setAskStart(true) // printing alone doesn't start the job
    } catch (err) {
      setError(err.response?.data?.detail || 'Couldn’t record the print. Try again.')
    } finally {
      setBusy(false)
    }
  }

  if (error && !job) return <p className="p-8 text-sm text-danger" role="alert">{error}</p>
  if (!job) return <p className="p-8 text-sm text-muted" role="status">Loading…</p>

  const cycle = job.assignments.at(-1)
  const personnel = cycle?.personnel.filter((p) => !p.removed_at).map((p) => p.full_name) ?? []
  const completed = job.status === 'COMPLETED'
  const services = job.category_names.map((n) => n.toLowerCase())

  return (
    <div className="min-h-screen bg-paper print:bg-white">
      <div className="sticky top-0 z-10 flex items-center justify-between border-b border-ink/[0.08] bg-paper/80 px-6 py-2.5 backdrop-blur-xl print:hidden">
        <Link to={`/requests/${id}`} className="btn btn-ghost"><ArrowLeft size={16} aria-hidden="true" /> Back to {job.tracking_no}</Link>
        <div className="flex items-center gap-3">
          {error && <p className="text-sm text-danger" role="alert">{error}</p>}
          <p className="text-sm text-muted">Paper: long bond (8.5 × 13 in), landscape.</p>
          <button type="button" className="btn btn-primary" onClick={print} disabled={busy}>
            <Printer size={16} aria-hidden="true" /> Print form
          </button>
        </div>
      </div>

      <div className="it-form-sheet mx-auto my-8 h-[8.5in] w-[13in] bg-white px-[0.3in] py-[0.2in] shadow-sm print:m-0 print:h-auto print:w-auto print:p-0 print:shadow-none">
        <article className="it-form relative w-[5.75in] text-[9.5pt] leading-[1.25] text-black">
          <p className="text-right text-[9pt]">Control No: <Blank value={job.tracking_no} width="1.55in" /></p>
          <img src="/mpsu-banner.png" alt="Mountain Province State University" className="mx-auto mt-[2px] h-[0.7in] w-[5.65in]" />
          <h1 className="mt-[6pt] text-center text-[11pt] leading-tight font-bold underline">
            INFORMATION AND COMMUNICATIONS TECHNOLOGY UNIT<br />IT SOLUTIONS FORM
          </h1>

          <div className="mt-[9pt] grid grid-cols-[3.3in_1fr] gap-y-[5pt]">
            <p>Name: <Blank value={job.client_name} width="2.65in" /></p>
            <p className="whitespace-nowrap">Date and Time: <Blank value={stamp(job.created_at)} width="1.4in" /></p>
            <p>Office/Unit: <Blank value={job.department_name} width="2.3in" /></p>
            <p>Gender:{Object.entries(GENDER_LABELS).map(([k, v]) => (
              <span key={k} className="ml-[0.5em]"><Blank value={job.client_gender === k ? '✓' : ''} width="1.4em" center />{v}</span>
            ))}</p>
          </div>

          <section className="mt-[8pt] border-[1.5pt] border-black px-[6pt] pt-[3pt] pb-[8pt]">
            <p className="italic">To be filled in by the ICT Director/Top Management</p>
            <h2 className="mt-[6pt] font-bold underline">SERVICES</h2>
            <div className="mt-[2pt] grid grid-cols-[2.6in_1fr] gap-y-[3pt] pl-[0.1in]">
              {SERVICES.flat().map((name, i) => name
                ? <p key={name}><span className="font-[serif]">{services.includes(name.toLowerCase()) ? '☒' : '☐'}</span> {name}</p>
                : <span key={i} />)}
              <p className="col-span-2 flex items-end whitespace-nowrap">
                <span className="font-[serif]">{services.includes('other') ? '☒' : '☐'}</span>&nbsp;Others, please specify:&nbsp;
                <Blank value={job.other_service} width="3.65in" />
              </p>
            </div>
            <p className="mt-[4pt]">Details:</p>
            <Ruled text={job.description} />
            <p className="mt-[8pt]">Required Period of Time to Accomplish: <Blank value={job.time_to_accomplish} width="0.6in" />
              <span className="ml-[1.2em]">Turnaround Time: <Blank value={completed ? formatHours(job.turnaround_hours) : ''} width="0.6in" /></span></p>
            <p className="mt-[8pt]">Date and Time Accomplished: <Blank value={completed ? stamp(job.closed_at) : ''} width="1.4in" />
              <span className="ml-[1.2em]">Status: <Blank value={job.closed_at ? STATUS_LABELS[job.status] : ''} width="1.05in" /></span></p>
            <p className="mt-[8pt]">Remarks: <Blank value={cycle?.result?.remarks} width="4.4in" /></p>
          </section>

          <p className="mt-[18pt]">CONFORMANCE:</p>
          <div className="mt-[22pt] flex items-end justify-between pr-[0.65in]">
            <Signature name={personnel} role="IT Solutions Personnel" />
            <Signature name={job.client_name} role="Client’s Signature" />
          </div>
          <p className="mt-[2pt] text-center">CONFIRMED:</p>
          <div className="mt-[22pt] flex justify-center"><Signature name={job.approval?.decided_by_name} role="ICT Director" /></div>

        </article>
      </div>
      {askStart && <ActionDialog action="start" job={job} onClose={() => setAskStart(false)}
        onDone={() => navigate(`/requests/${id}`)} />}
    </div>
  )
}

/** The form's "Details" lines with the text written on them: 3 lines, more if the text needs them.
 * Real borders, not a gradient: browsers print gradients as a blurry image. */
function Ruled({ text }) {
  const [rows, setRows] = useState(3)
  const measure = useCallback((el) => {
    if (el) setRows(Math.max(3, Math.round(el.offsetHeight / parseFloat(getComputedStyle(el).lineHeight))))
  }, [])
  return (
    <div className="relative mt-[6pt] w-[3.85in]">
      {Array.from({ length: rows }, (_, i) => <div key={i} className="h-[19pt] border-b border-black" />)}
      <p ref={measure} className="absolute inset-x-0 top-0 leading-[19pt] break-words whitespace-pre-line">{text}</p>
    </div>
  )
}

/** A fill-in line from the form, with the value written on it. */
function Blank({ value, width, center }) {
  return (
    <span className={`inline-block truncate border-b border-black align-bottom leading-tight ${center ? 'text-center' : 'px-[2pt]'}`} style={{ width }}>
      {value || ' '}
    </span>
  )
}

function Signature({ name, role }) {
  const names = [].concat(name || [])
  const wide = names.length > 1 // several personnel: a wider line, two names to a row, none cut off
  return (
    <div className={`${wide ? 'w-[3.4in]' : 'w-[1.5in]'} text-center`}>
      <p className={`grid ${wide ? 'grid-cols-2 gap-x-[8pt]' : ''} break-words border-b border-black text-[8.5pt] leading-tight`}>
        {names.length ? names.map((n) => <span key={n}>{n}</span>) : '\u00a0'}
      </p>
      <p>{role}</p>
    </div>
  )
}
