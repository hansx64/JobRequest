import { Download } from 'lucide-react'
import { useEffect, useState } from 'react'
import api, { formatCell, formatDate } from '../api'
import Dialog from './Dialog'

const RIGHT = new Set(['int', 'hours'])

/** Shows the workbook's sheets as they will be downloaded (same document as the export). */
export default function ExcelPreview({ query, onClose }) {
  const [doc, setDoc] = useState(null)
  const [error, setError] = useState('')
  const [sheet, setSheet] = useState(0)

  useEffect(() => {
    api.get(`/reports/document/?${query}`).then((r) => setDoc(r.data))
      .catch((err) => setError(err.response?.data?.detail || 'Couldn’t load the preview.'))
  }, [query])

  const s = doc?.sheets[sheet]
  return (
    <Dialog title="Excel preview" wide="xl" onClose={onClose} onSubmit={() => {}} closeLabel="Close"
      footer={<a href={`/api/reports/export/?${query}`} className="btn btn-primary"><Download size={16} aria-hidden="true" /> Download Excel</a>}>
      {error && <p className="text-sm text-danger" role="alert">{error}</p>}
      {!doc && !error && <p className="text-sm text-muted" role="status">Loading preview…</p>}
      {s && (
        <>
          <img src="/mpsu-header.jpg" alt="Mountain Province State University, Bontoc, Mountain Province" className="mb-2 block h-auto w-[760px] max-w-full" />
          <div className="mb-3 text-sm">
            <p className="text-base font-semibold">{doc.title}</p>
            <p className="text-muted">{[doc.organization, doc.office].filter(Boolean).join(' · ')}</p>
            <p className="text-muted">Job requests received {formatDate(doc.date_from)} to {formatDate(doc.date_to)}, grouped by {doc.group_label.toLowerCase()}</p>
          </div>
          <div className="overflow-auto rounded-lg border border-line" style={{ maxHeight: '50vh' }}>
            <table className="w-full border-collapse text-sm">
              <thead className="sticky top-0">
                <tr>
                  {s.columns.map(([label, kind]) => (
                    <th key={label} scope="col" className={`bg-brand px-3 py-2 font-semibold whitespace-nowrap text-paper ${RIGHT.has(kind) ? 'text-right' : 'text-left'}`}>{label}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="tabular-nums">
                {s.rows.length === 0 && <tr><td colSpan={s.columns.length} className="px-3 py-6 text-center text-muted">No job requests in this period.</td></tr>}
                {[...s.rows, ...(s.total ? [s.total] : [])].map((row, i) => (
                  <tr key={i} className={s.total && i === s.rows.length ? 'bg-brand-soft font-semibold' : 'border-b border-line'}>
                    {row.map((v, c) => {
                      const kind = s.columns[c][1]
                      return <td key={c} className={`px-3 py-1.5 align-top ${RIGHT.has(kind) ? 'text-right' : ''} ${kind === 'long' ? 'min-w-72' : 'whitespace-nowrap'}`}>{formatCell(kind, v)}</td>
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div role="tablist" aria-label="Sheets" className="mt-2 flex gap-1">
            {doc.sheets.map((x, i) => (
              <button key={x.name} type="button" role="tab" aria-selected={i === sheet} onClick={() => setSheet(i)}
                className={`rounded-md px-3 py-1.5 text-sm font-medium ${i === sheet ? 'bg-brand-soft text-brand' : 'text-muted hover:bg-zebra'}`}>
                {x.name} <span className="tabular-nums">({x.rows.length})</span>
              </button>
            ))}
          </div>
        </>
      )}
    </Dialog>
  )
}
