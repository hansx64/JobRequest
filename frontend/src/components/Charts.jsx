import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

// Theme tokens, so the charts follow light and dark mode.
const AXIS = { stroke: 'var(--color-muted)', fontSize: 12, tickLine: false, axisLine: { stroke: 'var(--color-line)' } }
const TOOLTIP = {
  cursor: { fill: 'var(--color-zebra)' },
  contentStyle: { borderRadius: 6, border: '1px solid var(--color-line)', background: 'var(--color-surface)', fontSize: 13, color: 'var(--color-ink)' },
}

const monthLabel = (m) => new Date(`${m}-01T00:00`).toLocaleDateString('en-PH', { month: 'short', year: '2-digit' })

/** Requests encoded vs completed per month. Two series: legend + table view (orange is low-contrast). */
export function TrendChart({ data }) {
  const rows = data.map((d) => ({ ...d, label: monthLabel(d.month) }))
  return (
    <figure>
      <div className="h-64" role="img" aria-label="Bar chart of requests encoded and completed per month. Table below.">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} barGap={2} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--color-line)" />
            <XAxis dataKey="label" {...AXIS} />
            <YAxis allowDecimals={false} {...AXIS} axisLine={false} />
            <Tooltip {...TOOLTIP} />
            <Legend iconType="square" iconSize={10} wrapperStyle={{ fontSize: 13, color: 'var(--color-ink)' }} />
            <Bar dataKey="encoded" name="Encoded" fill="var(--color-series-1)" radius={[4, 4, 0, 0]} maxBarSize={22} />
            <Bar dataKey="completed" name="Completed" fill="var(--color-series-2)" radius={[4, 4, 0, 0]} maxBarSize={22} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-muted hover:text-ink">Show as table</summary>
        <table className="table mt-2">
          <thead><tr><th scope="col">Month</th><th scope="col">Encoded</th><th scope="col">Completed</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.month}><td>{r.label}</td><td className="tabular-nums">{r.encoded}</td><td className="tabular-nums">{r.completed}</td></tr>)}</tbody>
        </table>
      </details>
    </figure>
  )
}

/** One series of totals per group: horizontal bars for names, columns for time. The report table is its table view. */
export function TotalsChart({ rows, time }) {
  const height = time ? 256 : Math.max(120, rows.length * 30 + 40)
  return (
    <div style={{ height }} role="img" aria-label="Bar chart of total requests per group. The table below has the same numbers.">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout={time ? 'horizontal' : 'vertical'} margin={{ top: 8, right: 24, left: time ? -16 : 8, bottom: 0 }}>
          <CartesianGrid horizontal={time} vertical={!time} stroke="var(--color-line)" />
          {time ? (
            <>
              <XAxis dataKey="label" {...AXIS} />
              <YAxis allowDecimals={false} {...AXIS} axisLine={false} />
            </>
          ) : (
            <>
              <XAxis type="number" allowDecimals={false} {...AXIS} />
              <YAxis type="category" dataKey="label" width={170} {...AXIS} axisLine={false} />
            </>
          )}
          <Tooltip {...TOOLTIP} />
          <Bar dataKey="total" name="Requests" fill="var(--color-series-1)" radius={time ? [4, 4, 0, 0] : [0, 4, 4, 0]} maxBarSize={22} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
