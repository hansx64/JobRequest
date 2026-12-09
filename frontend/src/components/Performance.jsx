import { CheckCircle2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { formatHours } from '../api'
import Dialog from './Dialog'

// Critically damped spring, 587 ms: rows and the period thumb settle without overshoot.
export const SPRING = 'transform 587ms linear(0, 0.057, 0.18, 0.321, 0.455, 0.573, 0.671, 0.75, 0.812, 0.86, 0.896, 0.924, 0.944, 0.96, 0.971, 0.979, 0.985, 0.989, 0.992, 0.994, 0.996, 0.997, 0.998, 0.999, 1)'
const ROW = 62
const PERIODS = [['month', 'Month'], ['quarter', 'Quarter']]
const monthName = (iso, opts) => new Date(`${iso}T00:00`).toLocaleDateString('en-PH', opts)

/** Animates a number toward `value` (instant when reduced motion is on). */
export function useCountUp(value, ms = 900) {
  const [shown, setShown] = useState(value)
  const from = useRef(value)
  useEffect(() => {
    const start = from.current
    from.current = value
    const duration = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : ms
    const t0 = performance.now()
    let raf
    const step = (t) => {
      const k = duration ? Math.min(1, (t - t0) / duration) : 1
      setShown(start + (value - start) * (1 - (1 - k) ** 3))
      if (k < 1) raf = requestAnimationFrame(step)
    }
    raf = requestAnimationFrame(step)
    return () => cancelAnimationFrame(raf)
  }, [value, ms])
  return shown
}

/** Month/quarter overview for the admin and front desk: intake completion plus each IT personnel's jobs. */
export default function Performance({ data, toast }) {
  const [period, setPeriod] = useState('month')
  const p = data[period]
  const title = period === 'month' ? monthName(p.start, { month: 'long' })
    : `${monthName(p.start, { month: 'long' })} to ${monthName(p.end, { month: 'long' })}`

  return (
    <section aria-label="This period's performance" className="grid grid-cols-[5fr_8fr] gap-4 max-[760px]:grid-cols-1">
      <div className="panel rounded-[22px] p-6">
        <p className="text-xs font-semibold tracking-wide text-muted uppercase">Requests received</p>
        <h2 className="mt-1 text-[30px] leading-tight font-semibold">{title}</h2>
        <PeriodSwitch value={period} onChange={setPeriod} />
        <CompletionGauge completed={p.completed} received={p.received} />
        <dl className="mt-6 grid grid-cols-2 border-t border-line">
          <Fact label="Completed" value={p.completed} className="border-r border-b" />
          <Fact label="Still open" value={p.open} className="border-b" />
          <Fact label="Avg completion time" value={formatHours(p.avg_hours)} className="border-r" />
          <Fact label="Days left" value={p.days_left} />
        </dl>
      </div>
      <PersonnelBoard rows={p.personnel} toast={toast} period={period} periodTitle={title} />
    </section>
  )
}

/** Segmented period control; the white thumb springs to the chosen option. `options`: [[key, label], ...]. */
export function PeriodSwitch({ value, onChange, options = PERIODS }) {
  const index = options.findIndex(([k]) => k === value)
  return (
    <div className="relative mt-4 grid rounded-lg bg-paper p-1" role="group" aria-label="Period"
      style={{ gridTemplateColumns: `repeat(${options.length}, 1fr)` }}>
      <span aria-hidden="true" className="absolute inset-y-1 left-1 rounded-md bg-surface shadow-sm ring-1 ring-ink/5"
        style={{ width: `calc((100% - 8px) / ${options.length})`, transform: `translateX(${index * 100}%)`, transition: SPRING }} />
      {options.map(([k, label]) => (
        <button key={k} type="button" aria-pressed={value === k} onClick={() => onChange(k)}
          className={`relative h-8 cursor-pointer rounded-md text-sm font-semibold ${value === k ? 'text-ink' : 'text-muted hover:text-ink'}`}>
          {label}
        </button>
      ))}
    </div>
  )
}

function CompletionGauge({ completed, received }) {
  const pct = received ? Math.round((completed / received) * 100) : 0
  const shown = useCountUp(pct)
  const arc = 'M 10 60 A 50 50 0 0 1 110 60'
  return (
    <div className="mx-auto mt-6 w-full max-w-[300px]">
      <div className="relative">
        <svg viewBox="0 0 120 64" className="w-full" aria-hidden="true">
          <path d={arc} pathLength="100" fill="none" stroke="var(--color-line)" strokeWidth="10" strokeLinecap="round" />
          <path d={arc} pathLength="100" fill="none" stroke="var(--color-brand)" strokeWidth="10" strokeLinecap="round"
            strokeDasharray="100" strokeDashoffset={100 - pct} style={{ transition: 'stroke-dashoffset 1s ease-out' }} />
        </svg>
        <p className="absolute inset-x-0 bottom-0 text-center text-[46px] leading-none font-semibold tabular-nums">{Math.round(shown)}%</p>
      </div>
      <p className="mt-2 text-center text-sm text-muted">completed of {received} {received === 1 ? 'request' : 'requests'} received</p>
    </div>
  )
}

function Fact({ label, value, className = '' }) {
  return (
    <div className={`border-line px-4 py-3 ${className}`}>
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="mt-0.5 text-xl font-semibold tabular-nums">{value}</dd>
    </div>
  )
}

function PersonnelBoard({ rows, toast, period, periodTitle }) {
  const [openId, setOpenId] = useState(null)
  const open = rows.find((r) => r.id === openId)
  const avg = rows.length ? rows.reduce((n, r) => n + r.completed, 0) / rows.length : 0
  const scale = Math.max(1, ...rows.map((r) => r.completed), avg) * 1.25 // bars fill 80% at the top count
  return (
    <div className="panel relative overflow-hidden rounded-[22px] p-6">
      <CompletionToast toast={toast} />
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg font-semibold">IT personnel</h2>
        <p className="flex items-center gap-4 text-xs text-muted">
          <span className="flex items-center gap-1.5"><span className="h-2 w-4 rounded-full bg-brand" aria-hidden="true" /> Jobs completed</span>
          <span className="flex items-center gap-1.5"><span className="h-3 w-0.5 bg-ink" aria-hidden="true" /> Team average</span>
        </p>
      </div>
      {rows.length === 0 ? (
        <p className="py-10 text-center text-sm text-muted">No active IT personnel yet. The admin adds them under Users.</p>
      ) : (
        <ol className="relative mt-3" style={{ height: rows.length * ROW }} aria-label={`IT personnel ranked by jobs completed this ${period}`}>
          {rows.map((r, i) => <PersonRow key={r.id} row={r} rank={i + 1} scale={scale} avg={avg} onOpen={() => setOpenId(r.id)} />)}
        </ol>
      )}
      {open && (
        <Dialog title={open.name} onClose={() => setOpenId(null)} onSubmit={() => setOpenId(null)} closeLabel="Close">
          <p className="text-sm text-muted">
            Jobs completed by service, {periodTitle}: {open.completed} completed, {open.open} open now.
          </p>
          {open.by_service.length === 0
            ? <p className="py-8 text-center text-sm text-muted">No completed jobs this {period} yet.</p>
            : <ServiceBars items={open.by_service} total={open.completed} />}
        </Dialog>
      )}
    </div>
  )
}

function PersonRow({ row, rank, scale, avg, onOpen }) {
  const completed = useCountUp(row.completed)
  const initials = row.name.split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase()
  const above = row.completed > avg
  return (
    <li className="absolute inset-x-0 top-0 h-[62px] border-b border-line"
      style={{ transform: `translateY(${(rank - 1) * ROW}px)`, transition: SPRING }}>
      <button type="button" onClick={onOpen} aria-haspopup="dialog"
        className="grid h-full w-full cursor-pointer grid-cols-[1.5rem_2.25rem_minmax(0,11rem)_1fr_7.5rem] items-center gap-3 rounded-md px-1 text-left hover:bg-paper
          max-[760px]:grid-cols-[1.5rem_1fr_6.5rem] max-[760px]:grid-rows-2 max-[760px]:gap-y-0">
        <span className="text-sm font-semibold text-muted tabular-nums max-[760px]:row-span-2"><span className="sr-only">Rank </span>{rank}</span>
        <span aria-hidden="true" className="grid size-9 place-items-center rounded-full bg-brand-soft text-xs font-semibold text-brand max-[760px]:hidden">{initials}</span>
        <span className="min-w-0 max-[760px]:col-start-2">
          <span className="block truncate text-sm font-semibold">{row.name}</span>
          {row.position && <span className="block truncate text-xs text-muted max-[760px]:hidden">{row.position}</span>}
        </span>
        <span className="relative h-2 rounded-full bg-paper max-[760px]:col-start-2 max-[760px]:row-start-2" aria-hidden="true">
          <span className={`absolute inset-0 origin-left rounded-full ${above ? 'bg-brand-hover' : 'bg-brand'}`}
            style={{ transform: `scaleX(${row.completed / scale})`, transition: 'transform 1s ease-out' }} />
          <span className="absolute -top-1 h-4 w-0.5 bg-ink" style={{ left: `${(avg / scale) * 100}%` }} />
        </span>
        <span className="text-right max-[760px]:col-start-3 max-[760px]:row-span-2 max-[760px]:row-start-1">
          <span className="block text-sm font-semibold tabular-nums">{Math.round(completed)} completed</span>
          <span className="block text-xs text-muted tabular-nums">{row.open} open{row.avg_hours != null && `, avg ${formatHours(row.avg_hours)}`}</span>
        </span>
      </button>
    </li>
  )
}

/** One labelled bar per service, sized as a share of the person's completed jobs; fills when scrolled into view. */
function ServiceBars({ items, total }) {
  const [shown, setShown] = useState(false)
  const ref = useRef(null)
  useEffect(() => {
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setShown(true); io.disconnect() } })
    io.observe(ref.current)
    return () => io.disconnect()
  }, [])
  return (
    <ul ref={ref} className={`mt-5 space-y-4 ${shown ? 'svc-in' : ''}`}>
      {items.map(({ service, completed }, i) => {
        const pct = Math.round((completed / total) * 100)
        return (
          <li key={service} className="grid grid-cols-[minmax(0,13rem)_1fr_4.5rem] items-center gap-4" style={{ '--d': `${i * 120}ms` }}>
            <span className="truncate text-sm" title={service}>{service}</span>
            <span role="progressbar" aria-valuenow={pct} aria-label={`${service}: ${completed} of ${total} jobs`}
              className="h-[9px] overflow-hidden rounded-full bg-brand-soft">
              <span className="svc-fill block h-full rounded-full" style={{ '--v': completed / total }} />
            </span>
            <span className="svc-value text-right text-sm font-semibold tabular-nums">{completed} <span className="font-normal text-muted">({pct}%)</span></span>
          </li>
        )
      })}
    </ul>
  )
}

function CompletionToast({ toast }) {
  return (
    <div role="status" className="pointer-events-none absolute inset-x-6 top-3 z-10 flex justify-center">
      <p className={`pointer-events-auto flex items-center gap-2 rounded-full bg-ink/90 px-4 py-2 text-sm text-paper shadow-lg backdrop-blur transition-all duration-300
        ${toast ? 'translate-y-0 opacity-100' : '-translate-y-16 opacity-0'}`}>
        {toast && <>
          <CheckCircle2 size={16} className="text-accent" aria-hidden="true" />
          {toast.personnel.join(', ') || 'Someone'} completed{' '}
          <Link to={`/requests/${toast.job_id}`} className="font-semibold underline">{toast.tracking_no}</Link>, {toast.service}
        </>}
      </p>
    </div>
  )
}
