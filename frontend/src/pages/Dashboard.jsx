import { BarChart3, Inbox, Users } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import api, { STATUS_LABELS, since } from '../api'
import { useLiveTick } from '../live'
import { useAuth } from '../auth'
import { ChartTable, TotalsChart, TrendChart } from '../components/Charts'
import Funnel from '../components/Funnel'
import PageHeader from '../components/PageHeader'
import SectionTabs from '../components/SectionTabs'
import Performance from '../components/Performance'

const TILES = ['PENDING_APPROVAL', 'APPROVED', 'ASSIGNED', 'IN_PROGRESS', 'FOR_RECOMMENDATION']
// Which job request section holds each open status.
const SECTION_OF = { PENDING_APPROVAL: 'pending', APPROVED: 'approved', ASSIGNED: 'queue', IN_PROGRESS: 'queue', FOR_RECOMMENDATION: 'queue' }

// The admin's and front desk's dashboard is split into three sections; IT personnel only have their queues.
const SECTIONS = [
  { id: 'work', label: 'Work queue', hint: 'Action needed now', icon: Inbox, unit: 'waiting',
    count: (d) => d.queues.reduce((n, q) => n + q.count, 0) },
  { id: 'flow', label: 'Request flow', hint: 'Workflow progress', icon: BarChart3, unit: 'this month',
    count: (d) => d.funnel.month.encoded },
  { id: 'team', label: 'Team', hint: 'IT personnel jobs', icon: Users, unit: 'done this month',
    count: (d) => d.completed_this_month },
]

export default function Dashboard() {
  const { user } = useAuth()
  const [data, setData] = useState(null)
  const [error, setError] = useState(false)
  const isTech = user.role === 'IT_PERSONNEL'
  const [params, setParams] = useSearchParams() // the open section lives in the URL, so Back returns to it
  const tab = SECTIONS.some((s) => s.id === params.get('tab')) ? params.get('tab') : 'work'

  const [toast, setToast] = useState(null)
  const seen = useRef(null) // completions already on screen; a new one gets a toast

  const load = useCallback(() => api.get('/dashboard/').then((r) => {
    const recent = r.data.performance?.quarter.recent ?? []
    const fresh = seen.current && recent.find((c) => !seen.current.has(c.id))
    if (fresh) {
      setToast(fresh)
      setTimeout(() => setToast(null), 3200)
    }
    seen.current = new Set(recent.map((c) => c.id))
    setData(r.data)
  }), [])

  const tick = useLiveTick() // reload on every change anywhere: queues and counts stay current
  useEffect(() => {
    load().catch(() => setError(true))
  }, [load, tick])

  return (
    <>
      <PageHeader title="Job Request Monitoring Dashboard" />
      <div className="space-y-5 px-6 py-5">
        {error && <p className="text-sm text-danger" role="alert">Couldn’t load the dashboard. Reload the page to try again.</p>}
        {!data && !error && <p className="text-sm text-muted" role="status">Loading…</p>}
        {data && isTech && <Queues queues={data.queues} />}
        {data && !isTech && (
          <>
            <SectionTabs label="Dashboard sections" sections={SECTIONS.map((s) => ({ ...s, count: s.count(data) }))} value={tab}
              onChange={(id) => setParams({ tab: id }, { replace: true })} />
            <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`} className="space-y-5">
              {tab === 'work' && <>
              <section aria-label="Open requests by status" className="grid grid-cols-6 gap-4">
                {TILES.map((s) => (
                  <Link key={s} to={`/requests?section=${SECTION_OF[s]}`} className="panel px-4 py-3 hover:border-line-strong">
                    <p className="text-sm text-muted">{STATUS_LABELS[s]}</p>
                    <p className="mt-1 text-2xl font-semibold tabular-nums">{data.counts[s] || 0}</p>
                  </Link>
                ))}
                <div className="panel px-4 py-3">
                  <p className="text-sm text-muted">Completed this month</p>
                  <p className="mt-1 text-2xl font-semibold tabular-nums">{data.completed_this_month}</p>
                </div>
              </section>
              <Queues queues={data.queues} />
              <section className="panel p-6" aria-labelledby="aging-heading">
                <h2 id="aging-heading" className="text-lg font-semibold">Open requests by waiting time</h2>
                <p className="mb-4 text-sm text-muted">Days since each open job request came in. First come, first served: the right side should stay short.</p>
                <TotalsChart rows={data.aging} time height={200} label="Column chart of open requests by days waiting. Table below." />
                <ChartTable rows={data.aging} group="Waiting" value="Open requests" />
              </section>
              </>}
              {tab === 'flow' && <>
                <Funnel data={data.funnel} services={data.services} />
                <section className="panel p-6" aria-labelledby="trend-heading">
                  <h2 id="trend-heading" className="text-lg font-semibold">Requests per month</h2>
                  <p className="mb-4 text-sm text-muted">Job requests received and completed over the last six months.</p>
                  <TrendChart data={data.trend} />
                </section>
              </>}
              {tab === 'team' && <Performance data={data.performance} toast={toast} />}
            </div>
          </>
        )}
      </div>
    </>
  )
}

function Queues({ queues }) {
  return <div className="grid grid-cols-2 gap-5">{queues.map((q) => <Queue key={q.status} queue={q} />)}</div>
}

function Queue({ queue }) {
  const headingId = `q-${queue.status}`
  return (
    <section className="panel" aria-labelledby={headingId}>
      <div className="flex items-baseline justify-between border-b border-line px-5 py-3">
        <h2 id={headingId} className="font-semibold">{queue.heading}</h2>
        <Link to={`/requests?section=${SECTION_OF[queue.status]}`} className="text-sm font-medium text-brand hover:underline">
          {queue.count > queue.items.length ? `View all ${queue.count}` : 'Open list'}
        </Link>
      </div>
      {queue.items.length === 0 ? (
        <p className="px-5 py-8 text-center text-sm text-muted">Nothing here right now.</p>
      ) : (
        <table className="table">
          <thead className="sr-only"><tr><th>Control no.</th><th>Client</th><th>Waiting</th></tr></thead>
          <tbody>
            {queue.items.map((j) => (
              <tr key={j.id}>
                <td className="font-semibold whitespace-nowrap tabular-nums">
                  <Link to={`/requests/${j.id}`} className="text-brand hover:underline">{j.tracking_no}</Link>
                </td>
                <td>
                  <p>{j.client_name}</p>
                  <p className="text-xs text-muted">{j.department_name}</p>
                  {j.printed && <p className="badge mt-1 bg-st-pending-bg text-st-pending">Printed, not handed over</p>}
                </td>
                <td className="text-right whitespace-nowrap text-muted tabular-nums" title={new Date(j.since).toLocaleString('en-PH')}>
                  {since(j.since)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
