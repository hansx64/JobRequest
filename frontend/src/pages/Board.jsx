import { Maximize, UserCheck, Wrench } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import api, { since } from '../api'
import { STATUS_STYLES } from '../components/StatusBadge'
import { connectLive, useLiveTick } from '../live'

const MAX = 8 // rows per column that fit a 16:9 screen; the rest are counted in the footer
// Sizes are in em of a font size tied to the screen height, so the board reads the same on any TV.
const COLUMNS = [
  { section: 'assigned', status: 'ASSIGNED', title: 'Assigned', icon: UserCheck, empty: 'No jobs waiting to start.',
    time: (j) => j.latest?.assigned_at },
  { section: 'in_progress', status: 'IN_PROGRESS', title: 'In progress', icon: Wrench, empty: 'No jobs in progress.',
    time: (j) => j.latest?.released_at },
]

/** Wall display for the office's big screen: assigned jobs on the left, jobs in progress on the right, live. */
export default function Board() {
  const [data, setData] = useState({})
  const [error, setError] = useState('')
  const [now, setNow] = useState(() => new Date())
  const [full, setFull] = useState(Boolean(document.fullscreenElement))
  const tick = useLiveTick()
  const minute = Math.floor(now / 60000) // reload each minute too: keeps "since" fresh and recovers after a drop

  useEffect(() => connectLive(), []) // this page has no Layout, which normally opens the live connection
  useEffect(() => {
    const clock = setInterval(() => setNow(new Date()), 10000)
    const onFull = () => setFull(Boolean(document.fullscreenElement))
    document.addEventListener('fullscreenchange', onFull)
    return () => { clearInterval(clock); document.removeEventListener('fullscreenchange', onFull) }
  }, [])
  useEffect(() => {
    let current = true
    Promise.all(COLUMNS.map((c) => api.get(`/requests/?section=${c.section}`)))
      .then((rs) => current && (setData(Object.fromEntries(rs.map((r, i) => [COLUMNS[i].section, r.data]))), setError('')))
      .catch((err) => current && setError([401, 403].includes(err.response?.status) ? 'signed-out' : 'offline'))
    return () => { current = false }
  }, [tick, minute])

  return (
    <div className="flex h-screen flex-col gap-[1em] overflow-hidden bg-paper p-[1.2em] text-[1.9vh] text-ink">
      <header className="flex items-center gap-[0.8em]">
        <img src="/ict-logo.png" alt="ICT" className="h-[2.6em]" />
        <h1 className="text-[1.9em] font-bold">ICT Job Board</h1>
        {error && (
          <p role="alert" className="rounded-full bg-danger-soft px-[0.8em] py-[0.2em] font-semibold text-danger">
            {error === 'signed-out' ? <>Signed out. <Link to="/login" className="underline">Log in again</Link></> : 'Can’t reach the server. Retrying…'}
          </p>
        )}
        <p className="ml-auto text-[2.2em] font-bold tabular-nums">
          {now.toLocaleTimeString('en-PH', { hour: 'numeric', minute: '2-digit' })}
          <span className="ml-[0.5em] text-[0.45em] font-medium text-muted">{now.toLocaleDateString('en-PH', { weekday: 'long', month: 'long', day: 'numeric' })}</span>
        </p>
        {!full && (
          <button type="button" className="btn btn-secondary" onClick={() => document.documentElement.requestFullscreen()}>
            <Maximize size={16} aria-hidden="true" /> Full screen
          </button>
        )}
      </header>

      <main className="grid min-h-0 flex-1 grid-cols-2 gap-[1.2em]">
        {COLUMNS.map((c) => <Column key={c.section} column={c} page={data[c.section]} />)}
      </main>
    </div>
  )
}

function Column({ column: c, page }) {
  const jobs = page?.results.slice(0, MAX) ?? []
  const more = (page?.count ?? 0) - jobs.length
  return (
    <section aria-labelledby={`board-${c.section}`} className="panel flex min-h-0 flex-col overflow-hidden">
      <h2 id={`board-${c.section}`} className={`flex items-center gap-[0.5em] px-[0.9em] py-[0.5em] text-[1.6em] font-bold ${STATUS_STYLES[c.status]}`}>
        <c.icon className="size-[1em]" aria-hidden="true" /> {c.title}
        <span className="ml-auto tabular-nums">{page ? page.count : '–'}</span>
      </h2>
      {page && jobs.length === 0 && <p className="m-auto text-[1.4em] text-muted">{c.empty}</p>}
      <ol className="min-h-0 flex-1 divide-y divide-line">
        {jobs.map((j, i) => (
          <li key={j.id} className="grid h-[11.2%] grid-cols-[2.2em_9.2em_minmax(0,1fr)_auto] items-center gap-[0.8em] px-[0.9em]">
            <span className="text-[1.3em] font-bold text-muted tabular-nums">#{i + 1}</span>
            <span className="whitespace-nowrap text-[1.5em] font-bold text-brand tabular-nums">{j.tracking_no}</span>
            <div className="min-w-0">
              <p className="truncate text-[1.3em] font-semibold">{j.client_name} <span className="font-normal text-muted">· {j.department_name}</span></p>
              <p className="truncate text-muted">{j.category_names.join(', ')} · <span className="font-medium text-ink">{j.latest?.personnel.join(', ')}</span></p>
            </div>
            <span className="text-[1.3em] font-semibold text-muted tabular-nums">{c.time(j) ? since(c.time(j)) : ''}</span>
          </li>
        ))}
      </ol>
      {more > 0 && <p className="border-t border-line px-[0.9em] py-[0.4em] text-[1.2em] font-semibold text-muted">+ {more} more</p>}
    </section>
  )
}
