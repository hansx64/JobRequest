import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import api, { STATUS_LABELS, since } from '../api'
import { useAuth } from '../auth'
import { TrendChart } from '../components/Charts'
import PageHeader from '../components/PageHeader'
import Performance from '../components/Performance'
import Priority from '../components/Priority'

const TILES = ['PENDING_APPROVAL', 'APPROVED', 'ASSIGNED', 'IN_PROGRESS', 'FOR_RECOMMENDATION']

export default function Dashboard() {
  const { user } = useAuth()
  const [data, setData] = useState(null)
  const [error, setError] = useState(false)
  const isTech = user.role === 'IT_PERSONNEL'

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

  useEffect(() => {
    load().catch(() => setError(true))
    const timer = setInterval(() => load().catch(() => {}), 30000) // keep queues and counts current
    return () => clearInterval(timer)
  }, [load])

  return (
    <>
      <PageHeader title="Dashboard" description={`Signed in as ${user.full_name || user.username}`} />
      <div className="space-y-6 p-8">
        {error && <p className="text-sm text-danger" role="alert">Couldn’t load the dashboard. Reload the page to try again.</p>}
        {!data && !error && <p className="text-sm text-muted" role="status">Loading…</p>}
        {data && (
          <>
            {!isTech && (
              <section aria-label="Open requests by status" className="grid grid-cols-6 gap-4">
                {TILES.map((s) => (
                  <Link key={s} to={`/requests?status=${s}`} className="panel px-4 py-3 hover:border-line-strong">
                    <p className="text-sm text-muted">{STATUS_LABELS[s]}</p>
                    <p className="mt-1 text-2xl font-semibold tabular-nums">{data.counts[s] || 0}</p>
                  </Link>
                ))}
                <div className="panel px-4 py-3">
                  <p className="text-sm text-muted">Completed this month</p>
                  <p className="mt-1 text-2xl font-semibold tabular-nums">{data.completed_this_month}</p>
                </div>
              </section>
            )}

            <div className="grid grid-cols-2 gap-6">
              {data.queues.map((q) => <Queue key={q.status} queue={q} />)}
            </div>

            {data.performance && <Performance data={data.performance} toast={toast} />}

            {data.trend && (
              <section className="panel p-6" aria-labelledby="trend-heading">
                <h2 id="trend-heading" className="font-semibold">Requests per month</h2>
                <p className="mb-4 text-sm text-muted">Encoded and completed over the last six months.</p>
                <TrendChart data={data.trend} />
              </section>
            )}
          </>
        )}
      </div>
    </>
  )
}

function Queue({ queue }) {
  const headingId = `q-${queue.status}`
  return (
    <section className="panel" aria-labelledby={headingId}>
      <div className="flex items-baseline justify-between border-b border-line px-5 py-3">
        <h2 id={headingId} className="font-semibold">{queue.heading}</h2>
        <Link to={`/requests?status=${queue.status}`} className="text-sm font-medium text-brand hover:underline">
          {queue.count > queue.items.length ? `View all ${queue.count}` : 'Open list'}
        </Link>
      </div>
      {queue.items.length === 0 ? (
        <p className="px-5 py-8 text-center text-sm text-muted">Nothing here right now.</p>
      ) : (
        <table className="table">
          <thead className="sr-only"><tr><th>Tracking no.</th><th>Client</th><th>Priority</th><th>Waiting</th></tr></thead>
          <tbody>
            {queue.items.map((j) => (
              <tr key={j.id}>
                <td className="font-semibold whitespace-nowrap tabular-nums">
                  <Link to={`/requests/${j.id}`} className="text-brand hover:underline">{j.tracking_no}</Link>
                </td>
                <td>
                  <p>{j.client_name}</p>
                  <p className="text-xs text-muted">{j.department_name}</p>
                </td>
                <td><Priority value={j.priority} /></td>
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
