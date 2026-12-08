import { ArrowLeft, Printer } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import api, { PRIORITY_LABELS, formatDate, formatDateTime } from '../api'

// shortcut: provisional layout built from the data design; replace with the office's job order template when it arrives.
export default function JobOrderPrint() {
  const { id } = useParams()
  const [job, setJob] = useState(null)
  const [settings, setSettings] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    Promise.all([api.get(`/requests/${id}/`), api.get('/settings/')])
      .then(([j, s]) => { setJob(j.data); setSettings(s.data) })
      .catch(() => setError('Couldn’t load the job order.'))
  }, [id])

  const print = async () => {
    setBusy(true)
    setError('')
    try {
      await api.post(`/requests/${id}/print/`) // every print is logged
      window.print()
    } catch (err) {
      setError(err.response?.data?.detail || 'Couldn’t record the print. Try again.')
    } finally {
      setBusy(false)
    }
  }

  if (error && !job) return <p className="p-8 text-sm text-danger" role="alert">{error}</p>
  if (!job) return <p className="p-8 text-sm text-muted" role="status">Loading…</p>

  const cycle = job.assignments.at(-1)
  const personnel = cycle?.personnel.filter((p) => !p.removed_at) ?? []
  const canPrint = job.actions.includes('print_job_order')

  return (
    <div className="min-h-screen bg-paper print:bg-white">
      <div className="sticky top-0 z-10 flex items-center justify-between border-b border-line bg-surface px-8 py-3 print:hidden">
        <Link to={`/requests/${id}`} className="btn btn-ghost"><ArrowLeft size={16} aria-hidden="true" /> Back to {job.tracking_no}</Link>
        <div className="flex items-center gap-3">
          {error && <p className="text-sm text-danger" role="alert">{error}</p>}
          {!canPrint && <p className="text-sm text-muted">The job order can be printed once personnel are assigned.</p>}
          <button type="button" className="btn btn-primary" onClick={print} disabled={!canPrint || busy}>
            <Printer size={16} aria-hidden="true" /> Print job order
          </button>
        </div>
      </div>

      <article className="job-order mx-auto my-8 w-[210mm] bg-white p-[12mm] text-[10.5pt] leading-snug text-black shadow-sm print:m-0 print:w-auto print:p-0 print:shadow-none">
        <header className="flex items-start justify-between gap-6 border-b-2 border-black pb-3">
          <div>
            {settings.organization_name && <p className="text-[9.5pt]">{settings.organization_name}</p>}
            <p className="text-[15pt] font-bold">{settings.office_name}</p>
            {settings.office_address && <p className="text-[9.5pt]">{settings.office_address}</p>}
            <h1 className="mt-3 text-[13pt] font-bold tracking-wide">Job Order</h1>
          </div>
          <div className="flex items-center gap-3 text-right">
            <div>
              <p className="text-[8.5pt]">Tracking no.</p>
              <p className="text-[14pt] font-bold tabular-nums">{job.tracking_no}</p>
              <p className="mt-1 text-[8.5pt]">Encoded {formatDateTime(job.created_at)}</p>
              {cycle && <p className="text-[8.5pt]">Assignment cycle {cycle.cycle_no}</p>}
            </div>
            <img src={`/api/requests/${id}/qr/`} alt={`QR code for ${job.tracking_no}`} className="size-[24mm]" />
          </div>
        </header>

        <Block title="Client">
          <Row cells={[['Name', job.client_name], ['Position', job.client_position], ['Contact no.', job.client_contact]]} />
          <Row cells={[['Department', job.department_name], ['Category', job.category_name], ['Priority', PRIORITY_LABELS[job.priority]]]} />
        </Block>

        <Block title="Request">
          <p className="min-h-[14mm] border border-black px-2 py-1.5 whitespace-pre-line">{job.description}</p>
        </Block>

        <Block title="Equipment">
          <Row cells={[['Type', job.equipment_type], ['Brand / model', job.equipment_brand_model],
            ['Serial no.', job.serial_no], ['Property no.', job.property_no]]} />
        </Block>

        <Block title="Assignment">
          <Row cells={[
            ['Assigned personnel', personnel.map((p) => p.full_name).join(', ')],
            ['Approved by', job.approval && `${job.approval.decided_by_name}, ${formatDate(job.approval.decided_at)}`],
            ['Date released', ''],
          ]} />
        </Block>

        <Block title="To be filled in by IT personnel">
          <Lines label="Work performed" count={4} />
          <Lines label="Technical findings" count={3} />
          <div className="mt-2 flex gap-8">
            <span>Outcome:</span>
            <span><Box /> Completed</span>
            <span><Box /> For recommendation</span>
          </div>
          <Lines label="Recommendation (part or action needed)" count={2} />
          <Row cells={[['Date performed', ''], ['Date returned', '']]} />
        </Block>

        <div className="mt-8 grid grid-cols-3 gap-8 text-center text-[9.5pt]">
          {[['Performed by', personnel.map((p) => p.full_name).join(', ')], ['Conforme (client)', job.client_name], ['Noted by', '']].map(([role, name]) => (
            <div key={role}>
              <p className="min-h-[5mm] border-b border-black pb-0.5 font-semibold">{name}</p>
              <p className="mt-1">{role}</p>
              <p className="text-[8pt]">Signature over printed name</p>
            </div>
          ))}
        </div>
      </article>
    </div>
  )
}

function Block({ title, children }) {
  return (
    <section className="mt-4 break-inside-avoid">
      <h2 className="mb-1.5 text-[9.5pt] font-bold">{title}</h2>
      {children}
    </section>
  )
}

function Row({ cells }) {
  return (
    <div className="grid border-collapse" style={{ gridTemplateColumns: `repeat(${cells.length}, minmax(0, 1fr))` }}>
      {cells.map(([label, value]) => (
        <div key={label} className="-mt-px -ml-px border border-black px-2 py-1">
          <p className="text-[8pt]">{label}</p>
          <p className="min-h-[5mm] font-semibold">{value}</p>
        </div>
      ))}
    </div>
  )
}

function Lines({ label, count }) {
  return (
    <div className="mt-2">
      <p className="text-[8.5pt]">{label}</p>
      {Array.from({ length: count }, (_, i) => <div key={i} className="h-[7mm] border-b border-black" />)}
    </div>
  )
}

const Box = () => <span className="inline-block size-[3.5mm] translate-y-[0.5mm] border border-black" aria-hidden="true" />
