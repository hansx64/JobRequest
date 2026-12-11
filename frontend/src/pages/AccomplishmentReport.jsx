import { FileDown } from 'lucide-react'
import { useEffect, useState } from 'react'
import api from '../api'
import { useLiveTick } from '../live'
import PageHeader from '../components/PageHeader'

const thisMonth = () => new Date().toLocaleDateString('en-CA').slice(0, 7) // YYYY-MM in local time

/** IT personnel: the HR office's monthly accomplishment report, with the daily accomplishments filled in from
 *  their returned job forms. Downloaded as Word so the rest of the form is finished by hand. */
export default function AccomplishmentReport() {
  const [month, setMonth] = useState(thisMonth)
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const tick = useLiveTick()

  useEffect(() => {
    let current = true
    api.get(`/reports/accomplishment/?month=${month}&preview=1`)
      .then((r) => current && (setData(r.data), setError('')))
      .catch((err) => current && setError(err.response?.data?.month || 'Couldn’t load the report.'))
    return () => { current = false }
  }, [month, tick])

  const label = new Date(`${month}-01T00:00`).toLocaleDateString('en-PH', { month: 'long', year: 'numeric' })

  return (
    <>
      <PageHeader title="Accomplishment report"
        description="The HR accomplishment form with your daily accomplishments filled in from your returned job forms. Download it, check it in Word, and fill in the rest." />
      <div className="max-w-4xl space-y-5 px-6 py-5">
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label htmlFor="ar-month" className="label">Month</label>
            <input id="ar-month" type="month" className="input w-auto" value={month} max={thisMonth()} required
              onChange={(e) => e.target.value && setMonth(e.target.value)} />
          </div>
          <a href={`/api/reports/accomplishment/?month=${month}`} download className="btn btn-primary">
            <FileDown size={16} aria-hidden="true" /> Download Word file
          </a>
        </div>

        {error && <p role="alert" className="field-error">{error}</p>}
        {!data && !error && <p className="text-sm text-muted" role="status">Loading…</p>}
        {data && (
          <section className="panel" aria-labelledby="ar-heading">
            <div className="border-b border-line px-5 py-3">
              <h2 id="ar-heading" className="font-semibold">What will be filled in for {label}</h2>
              <p className="text-sm text-muted">
                Name: {data.name || '(blank)'}. Position: {data.position || '(blank, ask the admin to add it to your account)'}.
              </p>
            </div>
            {data.days.length === 0 ? (
              <p className="px-5 py-8 text-center text-sm text-muted">
                No returned job forms with a date performed in {label} yet. The form downloads with the daily accomplishments empty.
              </p>
            ) : (
              <table className="table">
                <thead><tr><th scope="col" className="w-20">Date</th><th scope="col">Daily accomplishments</th></tr></thead>
                <tbody>
                  {data.days.map((d) => (
                    <tr key={d.day}>
                      <td className="font-semibold tabular-nums">{d.day}</td>
                      <td><ul className="list-disc space-y-1 pl-5">{d.lines.map((l, i) => <li key={i}>{l}</li>)}</ul></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        )}
      </div>
    </>
  )
}
