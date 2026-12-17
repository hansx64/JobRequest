import { ArrowLeft, Printer } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import api, { formatCell, formatDate, formatDateTime, formatHours } from '../api'

const RIGHT = new Set(['int', 'hours'])
const NOWRAP = new Set(['datetime', 'int', 'hours'])

/** PDF preview: the report on A4 landscape paper, printed or saved as PDF from the browser. */
export default function ReportPrint() {
  const [params] = useSearchParams()
  const query = params.toString()
  const [doc, setDoc] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.get(`/reports/document/?${query}`).then((r) => setDoc(r.data))
      .catch((err) => setError(err.response?.data?.detail || 'Couldn’t load the report.'))
  }, [query])

  if (error) return <p className="p-8 text-sm text-danger" role="alert">{error}</p>
  if (!doc) return <p className="p-8 text-sm text-muted" role="status">Loading…</p>

  const [summary, requests] = doc.sheets
  const t = doc.totals
  return (
    <div className="min-h-screen bg-paper print:min-h-0 print:bg-white">
      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-y-1 border-b border-ink/[0.08] bg-paper/80 px-2 py-2.5 sm:px-6 backdrop-blur-xl print:hidden">
        <Link to={`/reports?${query}`} className="btn btn-ghost"><ArrowLeft size={16} aria-hidden="true" /> Back to reports</Link>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 max-sm:px-2">
          <p className="text-sm text-muted">PDF preview · A4 landscape. In the print window, choose “Save as PDF” to keep a file.</p>
          <button type="button" className="btn btn-primary" onClick={() => window.print()}>
            <Printer size={16} aria-hidden="true" /> Print or save PDF
          </button>
        </div>
      </div>

      <div className="overflow-x-auto print:overflow-visible">{/* paper-size sheet: on a small screen only the sheet scrolls sideways */}
      <article className="report-sheet mx-auto my-8 w-[297mm] bg-white px-[10mm] py-[10mm] text-[9pt] leading-snug text-black shadow-sm print:m-0 print:w-auto print:p-0">
        <img src="/mpsu-header.jpg" alt="Mountain Province State University, Bontoc, Mountain Province"
          className="mb-[3mm] block h-auto w-full [print-color-adjust:exact]" />
        <header className="flex items-end justify-between gap-6 border-b-2 border-[#1E6B34] pb-[3mm]">
          <div className="flex items-center gap-[4mm]">
            <img src="/ict-logo.png" alt="" className="h-[14mm] w-auto" />
            <div>
              <p className="text-[8pt] text-[#555]">{[doc.organization, doc.office].filter(Boolean).join(' · ')}</p>
              <h1 className="text-[16pt] leading-tight font-bold">{doc.title}</h1>
              <p>Job requests received {formatDate(doc.date_from)} to {formatDate(doc.date_to)}, grouped by {doc.group_label.toLowerCase()}</p>
            </div>
          </div>
          <p className="text-right text-[8pt] text-[#555]">Generated {formatDateTime(doc.generated_at)}<br />by {doc.generated_by}</p>
        </header>

        <dl className="mt-[4mm] grid grid-cols-6 gap-[3mm]">
          {[['Requests', t.total], ['Open', t.open], ['Completed', t.completed], ['Disapproved or unresolved', t.closed_other],
            ['Avg wait for assignment', formatHours(t.avg_assignment_wait_hours)], ['Avg completion time', formatHours(t.avg_active_hours)]].map(([label, value]) => (
            <div key={label} className="rounded border border-[#d4d4d8] px-[3mm] py-[2mm]">
              <dt className="text-[7.5pt] text-[#555]">{label}</dt>
              <dd className="text-[14pt] font-semibold tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>

        <Section title={`Summary by ${doc.group_label.toLowerCase()}`} sheet={summary} />
        <Section title={`Job requests (${requests.rows.length})`} sheet={requests} small />

        <footer className="mt-[5mm] flex items-end justify-between gap-6 break-inside-avoid text-[7.5pt] text-[#555]">
          <ul className="list-disc pl-[4mm]">{doc.notes.map((n) => <li key={n}>{n}</li>)}</ul>
          <div className="w-[60mm] shrink-0 text-center text-[9pt] text-black">
            <p className="border-b border-black pt-[8mm]">{doc.generated_by}</p>
            <p>Prepared by</p>
          </div>
        </footer>
      </article>
      </div>
    </div>
  )
}

function Section({ title, sheet, small }) {
  const rows = [...sheet.rows, ...(sheet.total ? [sheet.total] : [])]
  return (
    <section className="mt-[5mm]">
      <h2 className="mb-[1.5mm] text-[10.5pt] font-bold">{title}</h2>
      {sheet.rows.length === 0 ? <p className="text-[#555]">No job requests in this period.</p> : (
        <table className={`w-full border-collapse ${small ? 'text-[7.5pt]' : ''}`}>
          <thead className="[print-color-adjust:exact]">
            <tr>
              {sheet.columns.map(([label, kind]) => (
                <th key={label} scope="col" className={`bg-[#1E6B34] px-[1.5mm] py-[1mm] align-bottom font-semibold text-white ${RIGHT.has(kind) ? 'text-right' : 'text-left'}`}>{label}</th>
              ))}
            </tr>
          </thead>
          <tbody className="tabular-nums">
            {rows.map((row, i) => (
              <tr key={i} className={`break-inside-avoid ${sheet.total && i === sheet.rows.length
                ? 'bg-[#E6F2E9] font-semibold [print-color-adjust:exact]' : 'border-b border-[#e4e4e8]'}`}>
                {row.map((v, c) => {
                  const kind = sheet.columns[c][1]
                  return <td key={c} className={`px-[1.5mm] py-[0.8mm] align-top ${RIGHT.has(kind) ? 'text-right' : ''} ${kind === 'long' ? 'min-w-[45mm]' : ''} ${NOWRAP.has(kind) || c === 0 ? 'whitespace-nowrap' : ''}`}>{formatCell(kind, v)}</td>
                })}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
