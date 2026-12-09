import { Plus, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import api, { PRIORITY_LABELS, STATUS_LABELS } from '../api'
import { useAuth } from '../auth'
import PageHeader from '../components/PageHeader'
import RequestCard from '../components/RequestCard'
import Pagination from '../components/Pagination'

const FILTERS = ['search', 'status', 'department', 'category', 'priority', 'date_from', 'date_to']

export default function Requests() {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams() // filters live in the URL so Back and links keep them
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [lookups, setLookups] = useState({ departments: [], categories: [] })
  const [search, setSearch] = useState(params.get('search') || '')
  const isTech = user.role === 'IT_PERSONNEL'
  const page = Number(params.get('page') || 1)
  const query = params.toString()

  useEffect(() => {
    Promise.all([api.get('/departments/'), api.get('/categories/')])
      .then(([d, c]) => setLookups({ departments: d.data, categories: c.data }))
      .catch(() => {})
  }, [])

  useEffect(() => {
    let current = true
    api.get(`/requests/?${query}`)
      .then((r) => current && (setData(r.data), setError('')))
      .catch((err) => current && setError(err.response?.data?.detail || 'Couldn’t load requests.'))
    return () => { current = false }
  }, [query])

  const setFilter = (key, value) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== 'page') next.delete('page')
    setParams(next)
  }
  const hasFilters = FILTERS.some((k) => params.get(k))

  const select = (key, label, options) => (
    <select className="input w-auto min-w-36" aria-label={label} value={params.get(key) || ''}
      onChange={(e) => setFilter(key, e.target.value)}>
      <option value="">{label}: all</option>
      {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    </select>
  )

  return (
    <>
      <PageHeader title={isTech ? 'My jobs' : 'Job requests'}
        description={isTech ? 'Jobs you are or were assigned to.' : 'Search, filter and open any request.'}>
        {user.role === 'FRONT_DESK' && (
          <Link to="/requests/new" className="btn btn-primary"><Plus size={16} aria-hidden="true" /> New request</Link>
        )}
      </PageHeader>

      <div className="px-6 py-5">
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <form role="search" className="relative w-80" onSubmit={(e) => { e.preventDefault(); setFilter('search', search.trim()) }}>
            <Search size={16} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-muted" aria-hidden="true" />
            <input type="search" className="input pl-9" placeholder="Tracking no., client, serial or property no."
              aria-label="Search requests" value={search} onChange={(e) => setSearch(e.target.value)}
              onBlur={() => search.trim() !== (params.get('search') || '') && setFilter('search', search.trim())} />
          </form>
          {select('status', 'Status', Object.entries(STATUS_LABELS))}
          {select('priority', 'Priority', Object.entries(PRIORITY_LABELS))}
          {select('department', 'Department', lookups.departments.map((d) => [d.id, d.name]))}
          {select('category', 'Category', lookups.categories.map((c) => [c.id, c.name]))}
          <label className="flex items-center gap-2 text-sm text-muted">
            From
            <input type="date" className="input w-auto" value={params.get('date_from') || ''}
              onChange={(e) => setFilter('date_from', e.target.value)} />
          </label>
          <label className="flex items-center gap-2 text-sm text-muted">
            To
            <input type="date" className="input w-auto" value={params.get('date_to') || ''}
              onChange={(e) => setFilter('date_to', e.target.value)} />
          </label>
          {hasFilters && (
            <button type="button" className="btn btn-ghost" onClick={() => { setSearch(''); setParams({}) }}>Clear filters</button>
          )}
        </div>

        {error ? (
          <p className="panel py-10 text-center text-danger" role="alert">{error}</p>
        ) : data === null ? (
          <p className="panel py-10 text-center text-muted" role="status">Loading requests…</p>
        ) : data.results.length === 0 ? (
          <p className="panel py-10 text-center text-muted">
            {hasFilters ? 'No requests match these filters.' : isTech ? 'No jobs assigned to you yet.' : 'No requests yet.'}
          </p>
        ) : (
          <ul className="grid grid-cols-[repeat(auto-fill,minmax(14rem,1fr))] gap-4" aria-label="Requests">
            {data.results.map((r) => <li key={r.id}><RequestCard job={r} canPrint={!isTech} /></li>)}
          </ul>
        )}
        {data && (
          <div className="panel mt-4 empty:hidden">
            <Pagination page={page} count={data.count} pageSize={24} onPage={(p) => setFilter('page', String(p))} />
          </div>
        )}
      </div>
    </>
  )
}
