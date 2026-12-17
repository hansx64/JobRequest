import { formatDuration } from '../api'
import { Bar, BarChart, CartesianGrid, LabelList, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

const NARROW = window.matchMedia('(max-width: 639px)').matches // phones: long group names wrap so the bars keep their room
const ANIMATE = !window.matchMedia('(prefers-reduced-motion: reduce)').matches

// Theme tokens, so the charts follow light and dark mode.
const AXIS = { stroke: 'var(--color-muted)', fontSize: 12, tickLine: false, axisLine: { stroke: 'var(--color-line)' } }
const TOOLTIP = {
  cursor: { fill: 'var(--color-zebra)' },
  contentStyle: { borderRadius: 6, border: '1px solid var(--color-line)', background: 'var(--color-surface)', fontSize: 13, color: 'var(--color-ink)' },
}

export const monthLabel = (m) => new Date(`${m}-01T00:00`).toLocaleDateString('en-PH', { month: 'short', year: '2-digit' })

/** Job requests received vs completed per month: two lines, so a widening gap (a growing backlog) is easy to see.
 *  Legend + table view, because the orange line is low-contrast. */
export function TrendChart({ data }) {
  const rows = data.map((d) => ({ ...d, label: monthLabel(d.month) }))
  return (
    <figure>
      <div className="h-64" role="img" aria-label="Line chart of job requests received and completed per month. Table below.">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 8, right: 16, left: -16, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--color-line)" />
            <XAxis dataKey="label" {...AXIS} padding={{ left: 16, right: 16 }} />
            <YAxis allowDecimals={false} {...AXIS} axisLine={false} />
            <Tooltip {...TOOLTIP} cursor={{ stroke: 'var(--color-line-strong)' }} />
            <Legend iconType="plainline" wrapperStyle={{ fontSize: 13 }}
              formatter={(name) => <span style={{ color: 'var(--color-ink)' }}>{name}</span>} />
            {/* full variable names: Tailwind only emits theme colours it can find written out */}
            {[['encoded', 'Job requests', 'var(--color-series-1)'], ['completed', 'Completed', 'var(--color-series-2)']].map(([key, name, color]) => (
              <Line key={key} type="linear" dataKey={key} name={name} stroke={color} strokeWidth={2}
                dot={{ r: 4, strokeWidth: 2, fill: 'var(--color-surface)' }} activeDot={{ r: 6 }} isAnimationActive={ANIMATE} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-muted hover:text-ink">Show as table</summary>
        <table className="table mt-2">
          <thead><tr><th scope="col">Month</th><th scope="col">Job requests</th><th scope="col">Completed</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.month}><td>{r.label}</td><td className="tabular-nums">{r.encoded}</td><td className="tabular-nums">{r.completed}</td></tr>)}</tbody>
        </table>
      </details>
    </figure>
  )
}

/** Average wait per month encoded, one column each. `format` turns minutes into the chosen unit's number. */
export function WaitingChart({ months, unit, format, perUnit }) {
  const rows = months.map((m, i) => ({ ...m, value: m.minutes == null ? null : m.minutes / perUnit,
    label: monthLabel(m.month) + (i === months.length - 1 ? ' (so far)' : '') }))
  const text = (r) => (r.minutes == null ? 'No requests' : format(r.minutes))
  return (
    <figure>
      <div className="h-64" role="img" aria-label={`Column chart of average waiting time per month, in ${unit}. Table below.`}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 24, right: 16, left: 0, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--color-line)" />
            <XAxis dataKey="label" {...AXIS} />
            <YAxis {...AXIS} axisLine={false} tickFormatter={(v) => v.toLocaleString('en-PH')} />
            <Tooltip {...TOOLTIP} itemStyle={{ color: 'var(--color-ink)' }}
              formatter={(_, __, item) => [`${text(item.payload)} ${unit} (${item.payload.requests} job requests)`, 'Average']} />
            <Bar dataKey="value" fill="var(--color-series-1)" radius={[4, 4, 0, 0]} maxBarSize={48} isAnimationActive={ANIMATE}>
              <LabelList valueAccessor={(entry) => (entry.payload.minutes == null ? '' : text(entry.payload))} position="top"
                fill="var(--color-ink)" fontSize={12} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-muted hover:text-ink">Show as table</summary>
        <table className="table mt-2">
          <thead><tr><th scope="col">Month</th><th scope="col" className="text-right">Average wait ({unit})</th><th scope="col" className="text-right">Job requests</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.month}><td>{r.label}</td><td className="text-right tabular-nums">{text(r)}</td><td className="text-right tabular-nums">{r.requests}</td></tr>)}</tbody>
        </table>
      </details>
    </figure>
  )
}

const TIME_PARTS = [['wait', 'Wait for assignment', 'var(--color-series-1)'], ['work', 'After assignment', 'var(--color-series-2)']]

/** One stacked bar per request: how long it waited for IT personnel, then how long until it was completed (minutes).
 *  The caller provides the table view. */
export function RequestTimesChart({ jobs }) {
  const longest = Math.max(...jobs.map((j) => j.wait + j.work))
  const [unit, per] = longest < 120 ? ['Minutes', 1] : longest < 5 * 1440 ? ['Hours', 60] : ['Days', 1440] // one axis that fits
  const rows = jobs.map((j) => ({ tracking_no: j.tracking_no, total: j.wait + j.work, wait: j.wait / per, work: j.work / per }))
  return (
    <div style={{ height: rows.length * 32 + 88 }} role="img"
      aria-label="Stacked bar chart of the time each request waited for assignment and took after it. Table below.">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 56, left: 8, bottom: 16 }}>
          <CartesianGrid horizontal={false} stroke="var(--color-line)" />
          <XAxis type="number" {...AXIS} label={{ value: unit, position: 'insideBottom', offset: -8, fontSize: 12, fill: 'var(--color-muted)' }} />
          <YAxis type="category" dataKey="tracking_no" width={88} interval={0} {...AXIS} axisLine={false} />
          <Tooltip {...TOOLTIP} itemStyle={{ color: 'var(--color-ink)' }} formatter={(v, name) => [formatDuration(v * per), name]} />
          <Legend verticalAlign="top" align="left" iconType="square" itemSorter={null} wrapperStyle={{ fontSize: 13, paddingBottom: 8 }}
            formatter={(name) => <span style={{ color: 'var(--color-ink)' }}>{name}</span>} />
          {TIME_PARTS.map(([key, name, color], i) => (
            <Bar key={key} dataKey={key} name={name} stackId="time" fill={color} stroke="var(--color-surface)" strokeWidth={1}
              maxBarSize={20} isAnimationActive={ANIMATE}>
              {i === 1 && <LabelList valueAccessor={(entry) => formatDuration(entry.payload.total)} position="right"
                fill="var(--color-ink)" fontSize={12} />}
            </Bar>
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

/** One series of totals per group: horizontal bars for names, columns for ordered buckets or time.
 *  The caller provides the table view (the report table, or ChartTable). */
export function TotalsChart({ rows, time, label = 'Bar chart of total requests per group. The table below has the same numbers.',
  labelWidth = 170 }) {
  const height = time ? 256 : Math.max(120, rows.length * (NARROW ? 46 : 30) + 40)
  return (
    <div style={{ height }} role="img" aria-label={label}>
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
              <YAxis type="category" dataKey="label" width={NARROW ? 116 : labelWidth} {...AXIS}
                tickFormatter={NARROW ? (v) => v.replaceAll('/', '/ ') : undefined} axisLine={false} />
            </>
          )}
          <Tooltip {...TOOLTIP} />
          <Bar dataKey="total" name="Requests" fill="var(--color-series-1)" isAnimationActive={ANIMATE} radius={time ? [4, 4, 0, 0] : [0, 4, 4, 0]} maxBarSize={22} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

/** "Show as table" view for a TotalsChart. */
export function ChartTable({ rows, group }) {
  return (
    <details className="mt-2 text-sm">
      <summary className="cursor-pointer text-muted hover:text-ink">Show as table</summary>
      <table className="table mt-2">
        <thead><tr><th scope="col">{group}</th><th scope="col" className="text-right">Requests</th></tr></thead>
        <tbody>{rows.map((r) => <tr key={r.label}><td>{r.label}</td><td className="text-right tabular-nums">{r.total}</td></tr>)}</tbody>
      </table>
    </details>
  )
}
