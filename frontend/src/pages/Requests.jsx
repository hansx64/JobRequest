import { CheckCircle2, History, Hourglass, LayoutGrid, LayoutList, List, PauseCircle, Plus, Search, UserCheck, Wrench } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import api, { STATUS_LABELS } from '../api'
import { useLiveTick } from '../live'
import { useAuth } from '../auth'
import PageHeader from '../components/PageHeader'
import RequestCard from '../components/RequestCard'
import RequestRow from '../components/RequestRow'
import Pagination from '../components/Pagination'
import SectionTabs from '../components/SectionTabs'

const PAGE = 24
// Same as ASSIGNED_ONCE in apps/job_requests/services.py: the form prints once IT personnel are assigned.
const PRINTABLE = new Set(['ASSIGNED', 'IN_PROGRESS', 'FOR_RECOMMENDATION', 'COMPLETED', 'CLOSED_UNRESOLVED'])
// Status filter, in workflow order. Cancelled is gone (no Cancel action); IT personnel only see jobs once assigned.
const FILTER_STATUSES = ['FOR_ASSIGNMENT', 'ASSIGNED', 'IN_PROGRESS', 'FOR_RECOMMENDATION', 'COMPLETED', 'DISAPPROVED', 'CLOSED_UNRESOLVED']
// Same sections as SECTIONS in apps/job_requests/views.py. `ranked`: first come, first served, so cards show #N.
const SECTIONS = {
  all: { label: 'All', icon: LayoutList, unit: 'in total', hint: 'Every job request', empty: 'No job requests yet.',
    caption: 'Every job request, newest first.' },
  assignment: { label: 'For assignment', icon: Hourglass, unit: 'waiting', hint: 'Waiting for IT personnel', ranked: true,
    empty: 'No requests are waiting for IT personnel.',
    caption: 'New requests waiting to be assigned IT personnel, in the order they came in.' },
  assigned: { label: 'Assigned', icon: UserCheck, unit: 'assigned', hint: 'With IT personnel, not started', ranked: true,
    empty: 'No assigned jobs are waiting to start.',
    caption: 'Assigned to IT personnel but not started yet, in the order they came in. Number 1 is next.' },
  in_progress: { label: 'In progress', icon: Wrench, unit: 'in progress', hint: 'Started, form not returned yet', ranked: true,
    empty: 'No jobs are in progress.',
    caption: 'Started jobs waiting for their returned form, in the order they came in.' },
  recommendation: { label: 'For recommendation', icon: PauseCircle, unit: 'for recommendation', hint: 'Waiting to resume or finish', ranked: true,
    empty: 'No jobs are marked for recommendation.',
    caption: 'Jobs marked for recommendation, waiting until a part or approval arrives, in the order they came in. Resume a job for a new assignment, or mark it finished.' },
  finished: { label: 'Finished', icon: CheckCircle2, unit: 'finished', hint: 'Completed or closed unresolved',
    empty: 'No finished job requests yet.',
    caption: 'Completed or closed unresolved job requests, latest first. Disapproved requests are under All.' },
}
const TECH_SECTIONS = ['all', 'assigned', 'in_progress', 'recommendation', 'finished'] // IT personnel only see jobs already assigned to them

export default function Requests() {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams() // filters live in the URL so Back and links keep them
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [search, setSearch] = useState(params.get('search') || '')
  const isTech = user.role === 'IT_PERSONNEL'
  const [view, setView] = useState(() => localStorage.getItem('requestsView') || 'cards') // remembered per computer
  const chooseView = (v) => { setView(v); localStorage.setItem('requestsView', v) }
  const page = Number(params.get('page') || 1)
  const shown = Object.keys(SECTIONS).filter((id) => !isTech || TECH_SECTIONS.includes(id))
  const section = shown.includes(params.get('section')) ? params.get('section') : 'all'
  const status = section === 'all' ? params.get('status') || '' : '' // status filter lives on the All section only
  const query = new URLSearchParams({ section, page, search: params.get('search') || '', status }).toString()

  const tick = useLiveTick() // reload when anything changes
  useEffect(() => {
    let current = true
    api.get(`/requests/?${query}`)
      .then((r) => current && (setData(r.data), setError('')))
      .catch((err) => current && setError(err.response?.data?.detail || 'Couldn’t load requests.'))
    return () => { current = false }
  }, [query, tick])

  const setFilter = (key, value) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== 'page') next.delete('page')
    setParams(next)
  }
  const hasSearch = Boolean(params.get('search') || status)
  const chooseSection = (id) => {
    const next = new URLSearchParams(params)
    next.set('section', id)
    next.delete('status')
    next.delete('page')
    setParams(next)
  }

  return (
    <>
      <PageHeader title={isTech ? 'My jobs' : 'Job requests'}
        description={isTech ? 'Jobs you are or were assigned to.' : 'Search and open any request.'}>
        {user.role === 'FRONT_DESK' && (
          <div className="flex flex-wrap gap-2">
            <Link to="/requests/past" className="btn btn-secondary"><History size={16} aria-hidden="true" /> Add past request</Link>
            <Link to="/requests/new" className="btn btn-primary"><Plus size={16} aria-hidden="true" /> New request</Link>
          </div>
        )}
      </PageHeader>

      <div className="px-2 py-4 sm:px-6 sm:py-5">
        <SectionTabs label="Job request sections" value={section} onChange={chooseSection}
          sections={shown.map((id) => ({ id, ...SECTIONS[id], count: data?.sections?.[id] ?? '–' }))} />
        <div role="tabpanel" id={`panel-${section}`} aria-labelledby={`tab-${section}`} className="mt-4">
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <form role="search" className="relative w-full sm:w-[28rem]" onSubmit={(e) => { e.preventDefault(); setFilter('search', search.trim()) }}>
            <Search size={16} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-muted" aria-hidden="true" />
            <input type="search" className="input pl-9" placeholder="Control no., client, serial or property no."
              aria-label="Search requests" value={search} onChange={(e) => setSearch(e.target.value)}
              onBlur={() => search.trim() !== (params.get('search') || '') && setFilter('search', search.trim())} />
          </form>
          {section === 'all' && (
            <select className="input w-auto min-w-44" aria-label="Status" value={status} onChange={(e) => setFilter('status', e.target.value)}>
              <option value="">Status: all</option>
              {FILTER_STATUSES.filter((v) => !isTech || PRINTABLE.has(v)).map((v) => <option key={v} value={v}>{STATUS_LABELS[v]}</option>)}
            </select>
          )}
          {hasSearch && (
            <button type="button" className="btn btn-ghost" onClick={() => { setSearch(''); setParams(section === 'all' ? {} : { section }) }}>Clear</button>
          )}
          <div role="group" aria-label="Show requests as" className="ml-auto flex rounded-lg border border-ink/12 bg-surface p-1">
            {[['cards', 'Cards', LayoutGrid], ['list', 'List', List]].map(([v, label, Icon]) => (
              <button key={v} type="button" aria-pressed={view === v} onClick={() => chooseView(v)}
                className={`flex h-9 items-center gap-1.5 rounded-md px-3 text-sm font-medium transition-colors ${view === v ? 'bg-brand text-paper' : 'text-muted hover:bg-zebra hover:text-ink'}`}>
                <Icon size={16} aria-hidden="true" /> {label}
              </button>
            ))}
          </div>
        </div>

        <p className="mb-3 text-sm text-muted">{SECTIONS[section].caption}</p>
        {error ? (
          <p className="panel py-10 text-center text-danger" role="alert">{error}</p>
        ) : data === null ? (
          <p className="panel py-10 text-center text-muted" role="status">Loading requests…</p>
        ) : data.results.length === 0 ? (
          <p className="panel py-10 text-center text-muted">
            {hasSearch ? 'No requests match this search or status.' : SECTIONS[section].empty}
          </p>
        ) : view === 'list' ? (
          <ul className="panel divide-y divide-line overflow-hidden" aria-label="Requests">
            {data.results.map((r, i) => (
              <RequestRow key={r.id} job={r} canPrint={user.role === 'FRONT_DESK' && PRINTABLE.has(r.status)} place={SECTIONS[section].ranked ? (page - 1) * PAGE + i + 1 : null} />
            ))}
          </ul>
        ) : (
          <ul className="grid grid-cols-[repeat(auto-fill,minmax(14rem,1fr))] gap-4" aria-label="Requests">
            {data.results.map((r, i) => (
              <li key={r.id}><RequestCard job={r} canPrint={user.role === 'FRONT_DESK' && PRINTABLE.has(r.status)} place={SECTIONS[section].ranked ? (page - 1) * PAGE + i + 1 : null} /></li>
            ))}
          </ul>
        )}
        {data && (
          <div className="panel mt-4 empty:hidden">
            <Pagination page={page} count={data.count} pageSize={PAGE} onPage={(p) => setFilter('page', String(p))} />
          </div>
        )}
        </div>
      </div>
    </>
  )
}
