import { Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'
import api, { formatDateTime, STATUS_LABELS } from '../api'
import { useLiveTick } from '../live'
import PageHeader from '../components/PageHeader'
import Pagination from '../components/Pagination'

// Show the log in the words the screens use (stored codes stay as they are).
const ACTION_LABELS = {
  LOGIN: 'signed in', LOGOUT: 'signed out', LOGIN_FAILED: 'sign-in failed',
  LOGIN_TRANSFER_REQUESTED: 'sign-in from another device requested', LOGIN_TRANSFER_APPROVED: 'sign-in moved to another device',
  LOGIN_TRANSFER_DENIED: 'sign-in from another device refused', LOGIN_TRANSFER_CANCELLED: 'sign-in from another device cancelled',
  LOGIN_TRANSFER_EXPIRED: 'sign-in from another device not answered',
  JOB_ORDER_PRINTED: 'form printed', JOB_ORDER_REPRINTED: 'form reprinted',
}
const actionLabel = (a) => ACTION_LABELS[a] || a.replaceAll('_', ' ').toLowerCase()
const KEY_LABELS = { tracking_no: 'control no.', department: 'office', categories: 'services', new_device_ip: 'new device IP' }
const value = (k, v) => (k === 'from' || k === 'to' ? STATUS_LABELS[v] || v : v)
const describe = (d) => Object.entries(d).map(([k, v]) => `${KEY_LABELS[k] || k.replaceAll('_', ' ')}: ${Array.isArray(v) && v.length === 2 && k !== 'personnel' && k !== 'added' && k !== 'removed' ? `${v[0] || '—'} → ${v[1] || '—'}` : Array.isArray(v) ? v.join(', ') || '—' : value(k, v) ?? '—'}`).join('; ')

export default function ActivityLog() {
  const [params, setParams] = useSearchParams()
  const [data, setData] = useState(null)
  const [actions, setActions] = useState([])
  const [error, setError] = useState('')
  const [search, setSearch] = useState(params.get('search') || '')
  const query = params.toString()
  const page = Number(params.get('page') || 1)

  useEffect(() => { api.get('/activity/actions/').then((r) => setActions(r.data)).catch(() => {}) }, [])
  const tick = useLiveTick() // reload when anything changes
  useEffect(() => {
    let current = true
    api.get(`/activity/?${query}`).then((r) => current && (setData(r.data), setError('')))
      .catch((err) => current && setError(err.response?.data?.detail || 'Couldn’t load the log.'))
    return () => { current = false }
  }, [query, tick])

  const setFilter = (k, v) => {
    const next = new URLSearchParams(params)
    if (v) next.set(k, v)
    else next.delete(k)
    if (k !== 'page') next.delete('page')
    setParams(next)
  }

  return (
    <>
      <PageHeader title="Activity log" description="Every sign-in, edit, status change and print, newest first." />
      <div className="px-2 py-4 sm:px-6 sm:py-5">
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <form role="search" className="relative w-full sm:w-72" onSubmit={(e) => { e.preventDefault(); setFilter('search', search.trim()) }}>
            <Search size={16} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-muted" aria-hidden="true" />
            <input type="search" className="input pl-9" placeholder="Control no., username, any detail" aria-label="Search the log"
              value={search} onChange={(e) => setSearch(e.target.value)} />
          </form>
          <select className="input w-auto" aria-label="Action" value={params.get('action') || ''} onChange={(e) => setFilter('action', e.target.value)}>
            <option value="">Action: all</option>
            {actions.map((a) => <option key={a} value={a}>{actionLabel(a)}</option>)}
          </select>
          <label className="flex items-center gap-2 text-sm text-muted">From
            <input type="date" className="input w-auto" value={params.get('date_from') || ''} onChange={(e) => setFilter('date_from', e.target.value)} />
          </label>
          <label className="flex items-center gap-2 text-sm text-muted">To
            <input type="date" className="input w-auto" value={params.get('date_to') || ''} onChange={(e) => setFilter('date_to', e.target.value)} />
          </label>
        </div>
        <div className="panel overflow-x-auto">
          <table className="table">
            <thead>
              <tr><th scope="col">When</th><th scope="col">Who</th><th scope="col">Action</th><th scope="col">Details</th><th scope="col">IP address</th></tr>
            </thead>
            <tbody>
              {error ? <tr><td colSpan={5} className="py-10 text-center text-danger" role="alert">{error}</td></tr>
                : !data ? <tr><td colSpan={5} className="py-10 text-center text-muted" role="status">Loading…</td></tr>
                  : data.results.length === 0 ? <tr><td colSpan={5} className="py-10 text-center text-muted">No entries match these filters.</td></tr>
                    : data.results.map((e) => (
                      <tr key={e.id}>
                        <td className="whitespace-nowrap text-muted">{formatDateTime(e.created_at)}</td>
                        <td className="whitespace-nowrap">{e.actor_name || '—'}</td>
                        <td className="whitespace-nowrap font-medium">{actionLabel(e.action)}</td>
                        <td className="max-w-xl text-muted">{describe(e.details)}</td>
                        <td className="whitespace-nowrap text-muted tabular-nums">{e.ip_address || '—'}</td>
                      </tr>
                    ))}
            </tbody>
          </table>
          {data && <Pagination page={page} count={data.count} pageSize={50} onPage={(p) => setFilter('page', String(p))} />}
        </div>
      </div>
    </>
  )
}
