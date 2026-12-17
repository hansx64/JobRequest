import { useEffect, useState } from 'react'
import { ChartTable, TotalsChart } from './Charts'
import { PeriodSwitch, useCountUp } from './Performance'

const STEPS = [['encoded', 'Job requests'], ['assigned', 'Assigned'], ['in_progress', 'Started'], ['completed', 'Completed']]
const OPTIONS = [['month', 'Month'], ['quarter', 'Quarter'], ['year', 'Year']]
// Gentle spring, 700 ms; bars only scale (no width animation).
const GROW = 'transform 700ms linear(0, 0.094 5.6%, 0.274 11.1%, 0.455 16.7%, 0.608 22.2%, 0.726 27.8%, 0.812 33.3%, 0.873 38.9%, 0.916 44.4%, 0.944 50%, 0.964 55.6%, 0.976 61.1%, 0.985 66.7%, 0.99 72.2%, 0.994 77.8%, 0.996 83.3%, 0.998 88.9%, 1 100%)'

/** Request flow for the chosen period: how far requests got (funnel) and what was asked for (by service).
 *  Switching the period springs the funnel bars. */
export default function Funnel({ data, services }) {
  const [period, setPeriod] = useState('month')
  const [ready, setReady] = useState(false) // first paint at zero, so the bars grow in when the section opens
  useEffect(() => { const id = requestAnimationFrame(() => setReady(true)); return () => cancelAnimationFrame(id) }, [])
  const f = data[period]

  return (
    <section className="panel p-4 sm:p-6" aria-labelledby="funnel-heading">
      <div className="flex flex-wrap items-start justify-between gap-x-6">
        <div>
          <h2 id="funnel-heading" className="text-lg font-semibold">Request flow</h2>
          <p className="text-sm text-muted">How far this {period}’s requests have got, and what they asked for.</p>
        </div>
        <div className="w-full sm:-mt-4 sm:w-80"><PeriodSwitch value={period} onChange={setPeriod} options={OPTIONS} /></div>
      </div>
      {f.encoded === 0 ? (
        <p className="py-10 text-center text-sm text-muted">No job requests this {period} yet.</p>
      ) : (
        <div className="mt-6 grid grid-cols-1 gap-8 md:grid-cols-2">
          <div>
            <h3 className="mb-3 text-sm font-semibold">Workflow steps reached</h3>
            <ol className="space-y-3">
              {STEPS.map(([key, label], i) => (
                <Step key={key} label={label} value={f[key]} of={f.encoded} delay={i * 50} ready={ready} />
              ))}
            </ol>
          </div>
          <div>
            <h3 className="text-sm font-semibold">Requests by service</h3>
            <p className="mb-2 text-xs text-muted">A request with several services counts under each.</p>
            <TotalsChart rows={services[period]} labelWidth={200} key={period}
              label={`Bar chart of requests per service this ${period}. Table below.`} />
            <ChartTable rows={services[period]} group="Service" />
          </div>
        </div>
      )}
    </section>
  )
}

function Step({ label, value, of, delay, ready }) {
  const shown = useCountUp(value, 700)
  const share = value / of
  return (
    <li className="grid grid-cols-[6rem_1fr_5rem] items-center gap-3 sm:grid-cols-[9rem_1fr_6.5rem] sm:gap-4">
      <span className="text-sm font-medium">{label}</span>
      <div className="h-9 overflow-hidden rounded-md bg-paper" aria-hidden="true">
        <div className="h-full origin-left bg-brand"
          style={{ transform: `scaleX(${ready ? share : 0})`, transition: GROW, transitionDelay: `${delay}ms` }} />
      </div>
      <span className="text-right tabular-nums">
        <span className="text-lg font-semibold">{Math.round(shown)}</span>
        <span className="ml-2 text-sm text-muted">{Math.round(share * 100)}%<span className="sr-only"> of job requests</span></span>
      </span>
    </li>
  )
}
