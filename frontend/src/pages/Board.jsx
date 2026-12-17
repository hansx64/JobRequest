import { Link2, Maximize, Monitor, UserCheck, Users, Wrench } from 'lucide-react'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Link, Navigate, useSearchParams } from 'react-router'
import api, { since } from '../api'
import { useAuth } from '../auth'
import Dialog from '../components/Dialog'
import TransferPrompt from '../components/TransferPrompt'
import { STATUS_STYLES } from '../components/StatusBadge'
import { connectLive, useLiveTick } from '../live'

// Sizes are in em of a font size tied to the screen height, so the board reads the same on any TV.
const COLUMNS = [
  { section: 'assigned', status: 'ASSIGNED', title: 'Assigned', icon: UserCheck, empty: 'No jobs waiting to start.',
    time: (j) => j.latest?.assigned_at },
  { section: 'in_progress', status: 'IN_PROGRESS', title: 'In progress', icon: Wrench, empty: 'No jobs in progress.',
    time: (j) => j.latest?.released_at },
]

/** Wall display for the office's big screen: assigned jobs on the left, jobs in progress on the right, live. */
export default function Board() {
  const key = useSearchParams()[0].get('key') || ''
  const { user } = useAuth()
  const staff = ['ADMIN', 'FRONT_DESK'].includes(user?.role)
  const [linkOpen, setLinkOpen] = useState(false)
  const [data, setData] = useState({})
  const [error, setError] = useState('')
  const [now, setNow] = useState(() => new Date())
  const [full, setFull] = useState(Boolean(document.fullscreenElement))
  const tick = useLiveTick()
  const minute = Math.floor(now / 60000) // reload each minute too: keeps "since" fresh and recovers after a drop

  useEffect(() => connectLive(key), [key]) // this page has no Layout, which normally opens the live connection
  useEffect(() => {
    const clock = setInterval(() => setNow(new Date()), 10000)
    const onFull = () => setFull(Boolean(document.fullscreenElement))
    document.addEventListener('fullscreenchange', onFull)
    return () => { clearInterval(clock); document.removeEventListener('fullscreenchange', onFull) }
  }, [])
  useEffect(() => {
    if (!key && !staff) return undefined
    let current = true
    api.get('/board/', { params: key ? { key } : {} })
      .then((r) => current && (setData(r.data), setError('')))
      .catch((err) => {
        if (!current) return
        if (err.response?.status === 403) setData({}) // a replaced link or ended login must not keep showing jobs
        setError(err.response?.status !== 403 ? 'Can’t reach the server. Retrying…' : key ? err.response.data.detail : 'signed-out')
      })
    return () => { current = false }
  }, [key, staff, tick, minute])

  if (!key && user === null) return <Navigate to="/login" replace />
  if (!key && user && !staff) return <Navigate to="/" replace />

  return (
    <div className="flex h-screen flex-col gap-[1em] overflow-hidden bg-paper p-[1.2em] text-[1.8vh] text-ink max-md:h-auto max-md:min-h-screen max-md:p-3 max-md:text-[14px]">
      <header className="flex items-center gap-[0.8em] max-md:flex-wrap">
        <img src="/ict-logo.png" alt="ICT" className="h-[2.6em]" />
        <h1 className="text-[1.9em] font-bold">ICT Job Board</h1>
        {error && (
          <p role="alert" className="rounded-full bg-danger-soft px-[0.8em] py-[0.2em] font-semibold text-danger">
            {error === 'signed-out' ? <>Signed out. <Link to="/login" className="underline">Log in again</Link></> : error}
          </p>
        )}
        <p className="ml-auto text-[2.2em] max-md:ml-0 font-bold tabular-nums">
          {now.toLocaleTimeString('en-PH', { hour: 'numeric', minute: '2-digit' })}
          <span className="ml-[0.5em] text-[0.45em] font-medium text-muted">{now.toLocaleDateString('en-PH', { weekday: 'long', month: 'long', day: 'numeric' })}</span>
        </p>
        {!full && staff && !key && (
          <button type="button" className="btn btn-secondary max-md:px-3" onClick={() => setLinkOpen(true)}>
            <Link2 size={16} aria-hidden="true" /> Big screen link
          </button>
        )}
        {!full && document.fullscreenEnabled && ( // not on iPhones
          <button type="button" className="btn btn-secondary max-md:px-3" onClick={() => document.documentElement.requestFullscreen()}>
            <Maximize size={16} aria-hidden="true" /> Full screen
          </button>
        )}
      </header>

      <main className="grid min-h-0 flex-1 max-md:content-start md:grid-cols-2 gap-[1.2em]">
        {COLUMNS.map((c) => <Column key={c.section} column={c} page={data[c.section]} />)}
      </main>
      {linkOpen && <LinkDialog onClose={() => setLinkOpen(false)} />}
      {!key && user && <TransferPrompt />}
    </div>
  )
}

/** The private link that opens the board on the big screen without a login; the admin and front desk can replace it. */
function LinkDialog({ onClose }) {
  const [key, setKey] = useState(null)
  const [pcs, setPcs] = useState(null)
  const [status, setStatus] = useState('')
  const [addresses, setAddresses] = useState([])
  const [host, setHost] = useState('')
  const field = useRef(null)
  // On the server itself the page is at localhost, which other PCs can't open: use the server's network address.
  const onServer = ['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname)
  const port = window.location.port ? `:${window.location.port}` : ''
  const hosts = onServer ? addresses.map((ip) => ip + port) : [window.location.host]
  const chosen = hosts.includes(host) ? host : hosts[0]
  const url = key && chosen ? `${window.location.protocol}//${chosen}/board?key=${key}` : ''
  useEffect(() => {
    const load = () => api.get('/board/link/')
      .then((r) => { setKey(r.data.key); setPcs(r.data.pcs); setAddresses(r.data.addresses ?? []) })
      .catch(() => setStatus('Couldn’t load the link.'))
    load()
    const timer = setInterval(load, 10000) // screens join and leave: keep the count current while this is open
    return () => clearInterval(timer)
  }, [])
  const copy = async () => {
    field.current.select()
    try {
      await navigator.clipboard.writeText(url) // only on https or localhost
    } catch {
      document.execCommand('copy') // plain http on the office LAN
    }
    setStatus('Link copied.')
  }
  const replace = async () => {
    if (!window.confirm('Make a new link? The big screen stops working until it opens the new link.')) return
    try {
      const r = await api.post('/board/link/')
      setKey(r.data.key)
      setPcs(r.data.pcs)
      setAddresses(r.data.addresses ?? [])
      setStatus('New link made. Open it on the big screen.')
    } catch {
      setStatus('Couldn’t make a new link.')
    }
  }
  return (
    <Dialog title="Big screen link" onClose={onClose} onSubmit={copy} closeLabel="Close"
      footer={<button type="submit" className="btn btn-primary" disabled={!url}>Copy link</button>}>
      <div className="space-y-3 text-sm">
        <p className="text-muted">Open this link on the big screen&rsquo;s computer to show the board without logging in.
          Anyone with the link can see the board, so share it only with the office.</p>
        {hosts.length > 1 && (
          <label className="block">
            <span className="mb-1 block font-medium">Network address</span>
            <select className="input" value={chosen} onChange={(e) => setHost(e.target.value)}>
              {hosts.map((h) => <option key={h} value={h}>{h}</option>)}
            </select>
            <span className="mt-1 block text-muted">This PC is on more than one network. Pick the one the big screen uses.</span>
          </label>
        )}
        {onServer && key && !hosts.length
          ? <p role="alert" className="font-medium text-danger">This PC isn&rsquo;t connected to a network, so other PCs can&rsquo;t open the board.</p>
          : <input ref={field} readOnly aria-label="Board link" className="input font-mono text-xs" value={url || 'Loading…'}
              onFocus={(e) => e.target.select()} />}
        <p className="flex items-center gap-2 font-medium">
          <Monitor size={16} className="text-muted" aria-hidden="true" />
          {pcs === null ? 'Checking screens…' : pcs === 0 ? 'No PC has this link open right now.'
            : `Open on ${pcs} ${pcs === 1 ? 'PC' : 'PCs'} right now.`}
        </p>
        <p role="status" className="min-h-5 font-medium text-brand">{status}</p>
        <button type="button" className="btn btn-secondary text-danger" onClick={replace} disabled={!key}>Make a new link</button>
      </div>
    </Dialog>
  )
}

function Column({ column: c, page }) {
  const jobs = page?.results ?? []
  const list = useRef(null)
  const [shown, setShown] = useState(0)
  const more = (page?.count ?? 0) - shown
  // Show only the rows that fit whole (long personnel lists make rows taller); the rest are counted in the footer.
  useLayoutEffect(() => {
    const ol = list.current
    const fit = () => {
      const rows = [...ol.children]
      rows.forEach((r) => { r.hidden = false })
      const bottom = ol.getBoundingClientRect().bottom
      const n = rows.findIndex((r) => r.getBoundingClientRect().bottom > bottom + 1)
      const visible = n === -1 ? rows.length : n
      rows.slice(visible).forEach((r) => { r.hidden = true })
      setShown(visible)
    }
    fit()
    const watch = new ResizeObserver(fit)
    watch.observe(ol)
    return () => watch.disconnect()
  }, [page])
  return (
    <section aria-labelledby={`board-${c.section}`} className="panel flex min-h-0 flex-col overflow-hidden">
      <h2 id={`board-${c.section}`} className={`flex items-center gap-[0.5em] px-[0.9em] py-[0.5em] text-[1.6em] font-bold ${STATUS_STYLES[c.status]}`}>
        <c.icon className="size-[1em]" aria-hidden="true" /> {c.title}
        <span className="ml-auto tabular-nums">{page ? page.count : '–'}</span>
      </h2>
      {page && jobs.length === 0 && <p className="m-auto text-[1.4em] text-muted">{c.empty}</p>}
      <ol ref={list} className="min-h-0 flex-1 divide-y divide-line overflow-hidden">
        {jobs.map((j, i) => (
          <li key={j.id} className="grid grid-cols-[2.2em_9.2em_minmax(0,1fr)_auto] items-center gap-[0.8em] max-md:grid-cols-[2.2em_minmax(0,1fr)_auto] max-md:gap-y-1 px-[0.9em] py-[0.5em]">
            <span className="text-[1.3em] font-bold text-muted tabular-nums">#{i + 1}</span>
            <span className="whitespace-nowrap text-[1.5em] font-bold text-brand tabular-nums">{j.tracking_no}</span>
            <div className="min-w-0 max-md:col-span-2 max-md:col-start-2">
              <p className="truncate text-[1.3em] font-semibold">{j.client_name} <span className="font-normal text-muted">· {j.department_name}</span></p>
              <p className="truncate text-muted">{j.category_names.join(', ')}</p>
              {/* every name in full: lines break between names, never inside one */}
              <p className="mt-[0.15em] flex gap-[0.4em] text-[1.15em] font-semibold">
                <Users className="mt-[0.2em] size-[1em] shrink-0 text-muted" aria-label="IT personnel" />
                <span>{j.latest?.personnel.map((name, k, all) => (
                  <span key={name} className="whitespace-nowrap">{name}{k < all.length - 1 && ','}</span>
                )).reduce((acc, el) => [...acc, ' ', el], [])}</span>
              </p>
            </div>
            <span className="text-[1.3em] font-semibold text-muted tabular-nums max-md:col-start-3 max-md:row-start-1">{c.time(j) ? since(c.time(j)) : ''}</span>
          </li>
        ))}
      </ol>
      {more > 0 && <p className="border-t border-line px-[0.9em] py-[0.4em] text-[1.2em] font-semibold text-muted">+ {more} more</p>}
    </section>
  )
}
