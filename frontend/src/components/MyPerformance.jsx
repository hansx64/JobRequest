import { useState } from 'react'
import { Link } from 'react-router'
import { formatDate, formatDuration } from '../api'
import { ChartTable, monthLabel, RequestTimesChart, TotalsChart } from './Charts'
import { Fact, PeriodSwitch } from './Performance'

const OPTIONS = [['month', 'Month'], ['quarter', 'Quarter'], ['year', 'Year']]

/** IT personnel's own finished jobs: how many, how long each took, and which services. Never shows colleagues. */
export default function MyPerformance({ data }) {
  const [period, setPeriod] = useState('month')
  const p = data.periods[period]
  const months = data.months.map((m) => ({ label: monthLabel(m.month), total: m.total }))

  return (
    <section className="panel p-4 sm:p-6" aria-labelledby="mine-heading">
      <div className="flex flex-wrap items-start justify-between gap-x-6">
        <div>
          <h2 id="mine-heading" className="text-lg font-semibold">My performance</h2>
          <p className="text-sm text-muted">Job requests you completed this {period}.</p>
        </div>
        <div className="w-full sm:-mt-4 sm:w-80"><PeriodSwitch value={period} onChange={setPeriod} options={OPTIONS} /></div>
      </div>
      <dl className="mt-6 grid grid-cols-2 rounded-lg md:grid-cols-4 border border-line">
        <Fact label="Completed" value={p.completed} className="border-r max-md:border-b" />
        <Fact label="Avg wait for assignment" value={formatDuration(p.avg_wait)} className="max-md:border-b md:border-r" />
        <Fact label="Avg time after assignment" value={formatDuration(p.avg_work)} className="border-r" />
        <Fact label="Avg total time" value={formatDuration(p.avg_total)} />
      </dl>

      {p.completed === 0 ? (
        <p className="py-10 text-center text-sm text-muted">No completed job requests this {period} yet.</p>
      ) : (
        <div className="mt-6 grid grid-cols-1 gap-8 md:grid-cols-[3fr_2fr]">
          <div>
            <h3 className="text-sm font-semibold">Time per request</h3>
            <p className="mb-2 text-xs text-muted">
              {p.jobs.length === 0 ? 'No times to show: past requests added from paper forms have none.'
                : `${p.completed > p.jobs.length ? `The latest ${p.jobs.length} with recorded times, newest first.` : 'Newest first.'} Time paused for a recommendation isn’t counted.`}
            </p>
            {p.jobs.length > 0 && <><RequestTimesChart key={period} jobs={p.jobs} />
            <details className="mt-2 overflow-x-auto text-sm">
              <summary className="cursor-pointer text-muted hover:text-ink">Show as table</summary>
              <table className="table mt-2">
                <thead>
                  <tr>
                    <th scope="col">Control no.</th><th scope="col">Completed</th>
                    <th scope="col" className="text-right">Wait for assignment</th>
                    <th scope="col" className="text-right">After assignment</th><th scope="col" className="text-right">Total</th>
                  </tr>
                </thead>
                <tbody>
                  {p.jobs.map((j) => (
                    <tr key={j.id}>
                      <td className="whitespace-nowrap"><Link to={`/requests/${j.id}`} className="font-semibold text-brand hover:underline">{j.tracking_no}</Link></td>
                      <td className="whitespace-nowrap">{formatDate(j.at)}</td>
                      <td className="text-right tabular-nums">{formatDuration(j.wait)}</td>
                      <td className="text-right tabular-nums">{formatDuration(j.work)}</td>
                      <td className="text-right tabular-nums">{formatDuration(j.wait + j.work)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details></>}
          </div>
          <div>
            <h3 className="text-sm font-semibold">Completed by service</h3>
            <p className="mb-2 text-xs text-muted">A request with several services counts under each.</p>
            <TotalsChart key={period} rows={p.services} label={`Bar chart of your completed requests per service this ${period}. Table below.`} />
            <ChartTable rows={p.services} group="Service" />
          </div>
        </div>
      )}

      <h3 className="mt-8 mb-2 text-sm font-semibold">Completed per month, last 6 months</h3>
      <TotalsChart rows={months} time label="Column chart of your completed requests per month. Table below." />
      <ChartTable rows={months} group="Month" />
    </section>
  )
}
