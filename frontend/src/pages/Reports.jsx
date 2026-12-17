import { FileSpreadsheet, FileText } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import api, { formatHours } from '../api'
import { useLiveTick } from '../live'
import { TotalsChart } from '../components/Charts'
import ExcelPreview from '../components/ExcelPreview'
import PageHeader from '../components/PageHeader'

const GROUPS = {
  department: 'Office', category: 'Category', status: 'Status', personnel: 'IT personnel',
  day: 'Day', week: 'Week', month: 'Month',
}
const TIME = new Set(['day', 'week', 'month'])
const localISO = (d) => d.toLocaleDateString('en-CA')

export default function Reports() {
  const [params, setParams] = useSearchParams()
  const today = new Date()
  const filters = {
    date_from: params.get('date_from') || localISO(new Date(today.getFullYear(), today.getMonth(), 1)),
    date_to: params.get('date_to') || localISO(today),
    group_by: params.get('group_by') || 'department',
  }
  const query = new URLSearchParams(filters).toString()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [excel, setExcel] = useState(false)

  const tick = useLiveTick() // reload when anything changes
  useEffect(() => {
    let current = true
    api.get(`/reports/?${query}`)
      .then((r) => current && (setData(r.data), setError('')))
      .catch((err) => current && setError(err.response?.data?.detail || 'Couldn’t load the report.'))
    return () => { current = false }
  }, [query, tick])

  const set = (k) => (e) => e.target.value && setParams({ ...filters, [k]: e.target.value })
  const presets = [
    ['This month', new Date(today.getFullYear(), today.getMonth(), 1), today],
    ['Last month', new Date(today.getFullYear(), today.getMonth() - 1, 1), new Date(today.getFullYear(), today.getMonth(), 0)],
    ['This year', new Date(today.getFullYear(), 0, 1), today],
  ]

  return (
    <>
      <PageHeader title="Reports" description="Job requests received in the chosen period, grouped your way.">
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn btn-secondary" onClick={() => setExcel(true)}><FileSpreadsheet size={16} aria-hidden="true" /> Preview Excel</button>
          <Link to={`/reports/print?${query}`} className="btn btn-secondary"><FileText size={16} aria-hidden="true" /> Preview PDF</Link>
        </div>
      </PageHeader>

      <div className="space-y-5 px-2 py-4 sm:px-6 sm:py-5">
        <div className="flex flex-wrap items-end gap-3 print:hidden">
          <label className="text-sm"><span className="label">From</span>
            <input type="date" className="input w-auto" value={filters.date_from} max={filters.date_to} onChange={set('date_from')} />
          </label>
          <label className="text-sm"><span className="label">To</span>
            <input type="date" className="input w-auto" value={filters.date_to} min={filters.date_from} onChange={set('date_to')} />
          </label>
          <div className="flex flex-wrap gap-1" role="group" aria-label="Quick periods">
            {presets.map(([label, from, to]) => (
              <button key={label} type="button" className="btn btn-ghost max-sm:px-3"
                onClick={() => setParams({ ...filters, date_from: localISO(from), date_to: localISO(to) })}>{label}</button>
            ))}
          </div>
          <label className="text-sm sm:ml-auto"><span className="label">Group by</span>
            <select className="input w-auto" value={filters.group_by} onChange={set('group_by')}>
              {Object.entries(GROUPS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
        </div>

        {error && <p className="text-sm text-danger" role="alert">{error}</p>}
        {!data && !error && <p className="text-sm text-muted" role="status">Loading…</p>}
        {data && (
          <>
            <section className="grid grid-cols-2 gap-3 md:grid-cols-4 md:gap-4" aria-label="Totals for the period">
              {[['Requests', data.totals.total], ['Completed', data.totals.completed],
                ['Avg wait for assignment', formatHours(data.totals.avg_assignment_wait_hours)],
                ['Avg completion time', formatHours(data.totals.avg_active_hours)]].map(([label, value]) => (
                <div key={label} className="panel px-4 py-3">
                  <p className="text-sm text-muted">{label}</p>
                  <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
                </div>
              ))}
            </section>

            {data.rows.length === 0 ? (
              <div className="panel px-6 py-12 text-center text-sm text-muted">No job requests in this period.</div>
            ) : (
              <>
                <section className="panel p-4 sm:p-6 break-inside-avoid" aria-labelledby="chart-heading">
                  <h2 id="chart-heading" className="mb-4 font-semibold">Requests by {data.group_label.toLowerCase()}</h2>
                  <TotalsChart rows={data.rows} time={TIME.has(filters.group_by)} />
                </section>
                <div className="panel overflow-x-auto">
                  <table className="table">
                    <thead>
                      <tr>
                        <th scope="col">{data.group_label}</th>
                        <th scope="col" className="text-right">Total</th>
                        <th scope="col" className="text-right">Open</th>
                        <th scope="col" className="text-right">Completed</th>
                        <th scope="col" className="text-right">Disapproved or unresolved</th>
                        <th scope="col" className="text-right">Avg wait for assignment</th>
                        <th scope="col" className="text-right">Avg completion time</th>
                      </tr>
                    </thead>
                    <tbody className="tabular-nums">
                      {[...data.rows, { label: 'All requests', ...data.totals, isTotal: true }].map((r) => (
                        <tr key={r.label} className={r.isTotal ? 'font-semibold' : ''}>
                          <td>{r.label}</td>
                          <td className="text-right">{r.total}</td>
                          <td className="text-right">{r.open}</td>
                          <td className="text-right">{r.completed}</td>
                          <td className="text-right">{r.closed_other}</td>
                          <td className="text-right">{formatHours(r.avg_assignment_wait_hours)}</td>
                          <td className="text-right">{formatHours(r.avg_active_hours)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="text-xs text-muted">
                  Completion time runs from encoding to completion and leaves out time spent waiting for parts (For recommendation).
                  Wait for assignment runs from encoding to the first assignment of IT personnel. A request with several personnel counts once for each person.
                </p>
              </>
            )}
          </>
        )}
      </div>
      {excel && <ExcelPreview query={query} onClose={() => setExcel(false)} />}
    </>
  )
}
