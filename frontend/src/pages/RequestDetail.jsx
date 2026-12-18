import { ArrowLeft, Pencil, Printer } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import api, { GENDER_LABELS, STATUS_LABELS, formatDate, formatDateTime } from '../api'
import { useLiveTick } from '../live'
import ActionDialog, { ACTIONS } from '../components/RequestActions'
import StatusBadge from '../components/StatusBadge'

export default function RequestDetail() {
  const { id } = useParams()
  const [job, setJob] = useState(null)
  const [error, setError] = useState('')
  const [action, setAction] = useState(null)
  const [notice, setNotice] = useState('')

  const load = useCallback(() => {
    api.get(`/requests/${id}/`).then((r) => setJob(r.data))
      .catch((err) => setError(err.response?.status === 404 ? 'This request doesn’t exist or isn’t assigned to you.' : 'Couldn’t load the request.'))
  }, [id])
  const tick = useLiveTick()
  useEffect(load, [load, tick])

  if (error) return <p className="p-8 text-sm text-danger" role="alert">{error}</p>
  if (!job) return <p className="p-8 text-sm text-muted" role="status">Loading…</p>

  const past = job.history[0]?.to_status === 'COMPLETED' // added from an old paper form: its steps were never recorded
  const can = (a) => job.actions.includes(a)
  const done = (data) => {
    setAction(null)
    setJob(data)
    setNotice(data.needs_reprint ? 'Personnel changed after the form was printed. Open Print form and reprint it so the form shows the right names.' : '')
  }

  return (
    <>
      <header className="px-2 pt-5 pb-1 sm:px-6">
        <Link to="/requests" className="inline-flex items-center gap-1 text-sm text-muted hover:text-ink">
          <ArrowLeft size={14} aria-hidden="true" /> Job requests
        </Link>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <h1 className="text-[26px] leading-tight font-bold tracking-tight tabular-nums">{job.tracking_no}</h1>
            <StatusBadge status={job.status} />
          </div>
          <div className="flex flex-wrap gap-2">
            {Object.keys(ACTIONS).filter(can).map((a) => (
              <button key={a} type="button" className={`btn ${ACTIONS[a].style}`} onClick={() => setAction(a)}>
                {ACTIONS[a].label}
              </button>
            ))}
            {can('print_job_order') && (
              <Link to={`/requests/${job.id}/print`} className="btn btn-secondary"><Printer size={15} aria-hidden="true" /> Print form</Link>
            )}
            {can('edit') && (
              <Link to={`/requests/${job.id}/edit`} className="btn btn-secondary"><Pencil size={15} aria-hidden="true" /> Edit details</Link>
            )}
          </div>
        </div>
      </header>

      {notice && (
        <p role="status" className="mx-2 mt-6 sm:mx-8 rounded-md border border-st-pending/30 bg-st-pending-bg px-4 py-3 text-sm text-st-pending">{notice}</p>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_20rem] gap-5 px-2 py-4 sm:px-6 sm:py-5">
        <div className="space-y-6">
          {job.approval?.decision === 'DISAPPROVED' && (
            <p className="rounded-md border border-st-disapproved/30 bg-st-disapproved-bg px-4 py-3 text-sm text-st-disapproved">
              Disapproved by {job.approval.decided_by_name} on {formatDateTime(job.approval.decided_at)}: {job.approval.remarks}
            </p>
          )}
          <Section title="Request">
            <Item label="Name">{job.client_name}</Item>
            <Item label="Office/Unit">{job.department_name}</Item>
            <Item label="Gender">{GENDER_LABELS[job.client_gender]}</Item>
            <Item label={job.category_names.length > 1 ? 'Services' : 'Service'}>{job.category_names.map((n) => (n.trim().toLowerCase() === 'other' && job.other_service ? `Other: ${job.other_service}` : n)).join(', ')}</Item>
            <Item label="Time to accomplish">{job.time_to_accomplish}</Item>
            <Item label="Details" wide><span className="whitespace-pre-line">{job.description}</span></Item>
          </Section>
          {[...job.assignments].reverse().map((a) => <Cycle key={a.id} cycle={a} past={past} />)}
        </div>

        <aside className="space-y-6">
          <section className="panel p-5" aria-labelledby="history-heading">
            <h2 id="history-heading" className="font-semibold">Status history</h2>
            <ol className="mt-4 space-y-4 border-l-2 border-line pl-4">
              {job.history.map((h) => (
                <li key={h.id} className="relative">
                  <span className="absolute top-1.5 -left-[1.4rem] size-2.5 rounded-full border-2 border-surface bg-brand" aria-hidden="true" />
                  <p className="text-sm font-semibold">{past ? 'Completed (past job request, added from its paper form)' : h.from_status ? STATUS_LABELS[h.to_status] : 'Job request received'}</p>
                  <p className="text-xs text-muted">{formatDateTime(h.changed_at)} · {h.changed_by_name}</p>
                  {h.remarks && <p className="mt-1 text-sm whitespace-pre-line">{h.remarks}</p>}
                </li>
              ))}
            </ol>
          </section>
          {job.print_logs.length > 0 && (
            <section className="panel p-5" aria-labelledby="prints-heading">
              <h2 id="prints-heading" className="font-semibold">Form prints</h2>
              <ul className="mt-3 space-y-2 text-sm">
                {job.print_logs.map((p, i) => (
                  <li key={p.id}>
                    <p>{i === 0 ? 'Printed' : 'Reprinted'} {p.cycle_no ? `for cycle ${p.cycle_no}` : 'before assignment'}</p>
                    <p className="text-xs text-muted">{formatDateTime(p.printed_at)}, {p.printed_by_name}</p>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <p className="text-xs text-muted">{past ? `Received on ${formatDateTime(job.created_at)}. Added by ${job.created_by_name}.` : `Received by ${job.created_by_name} on ${formatDateTime(job.created_at)}`}</p>
        </aside>
      </div>

      {action && <ActionDialog action={action} job={job} onClose={() => setAction(null)} onDone={done} />}
    </>
  )
}

function Cycle({ cycle, past }) {
  const r = cycle.result
  return (
    <Section title={past ? 'Work done' : `Assignment cycle ${cycle.cycle_no}`}>
      <Item label="Personnel" wide>
        <ul className="flex flex-wrap gap-2">
          {cycle.personnel.map((p) => (
            <li key={p.id} className={`rounded-md border border-line px-2.5 py-1 ${p.removed_at ? 'text-muted line-through' : ''}`}>
              {p.full_name}{p.removed_at && <span className="sr-only"> (removed {formatDateTime(p.removed_at)})</span>}
            </li>
          ))}
        </ul>
      </Item>
      {!past && <Item label="Assigned">{formatDateTime(cycle.assigned_at)} by {cycle.assigned_by_name}</Item>}
      {cycle.released_at && <Item label="Form released">{`${formatDateTime(cycle.released_at)} by ${cycle.released_by_name}`}</Item>}
      {cycle.part_available_at && <Item label="Part available">{formatDate(cycle.part_available_at)}</Item>}
      {r && (
        <>
          <Item label="Outcome"><span className="font-semibold">{STATUS_LABELS[r.outcome]}</span></Item>
          <Item label="Date performed">{formatDate(r.date_performed)}</Item>
          <Item label="Date returned">{formatDate(r.date_returned)}</Item>
          <Item label="Work performed" wide><span className="whitespace-pre-line">{r.work_performed}</span></Item>
          <Item label="Technical findings" wide><span className="whitespace-pre-line">{r.technical_findings}</span></Item>
          {r.recommendation && <Item label="Recommendation" wide><span className="whitespace-pre-line">{r.recommendation}</span></Item>}
          {r.remarks && <Item label="Remarks" wide><span className="whitespace-pre-line">{r.remarks}</span></Item>}
          <Item label="Encoded" wide>{formatDateTime(r.created_at)} by {r.encoded_by_name}</Item>
        </>
      )}
    </Section>
  )
}

export function Section({ title, children, actions }) {
  return (
    <section className="panel p-4 sm:p-6">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">{title}</h2>
        {actions}
      </div>
      <dl className="mt-4 grid grid-cols-2 gap-x-6 sm:grid-cols-3 gap-y-4 text-sm">{children}</dl>
    </section>
  )
}

export function Item({ label, children, wide }) {
  return (
    <div className={wide ? 'col-span-full' : ''}>
      <dt className="text-muted">{label}</dt>
      <dd className="mt-0.5">{children || '—'}</dd>
    </div>
  )
}
