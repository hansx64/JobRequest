import { useEffect, useState } from 'react'
import api, { fieldErrors, formatDateTime } from '../api'
import Field from '../components/Field'
import PageHeader from '../components/PageHeader'
import SubmitButton from '../components/SubmitButton'

export default function Settings() {
  const [form, setForm] = useState(null)
  const [errors, setErrors] = useState({})
  const [saved, setSaved] = useState(false)
  const [busy, setBusy] = useState(false)

  const [syncLogs, setSyncLogs] = useState(null)
  useEffect(() => { api.get('/sync-logs/').then((r) => setSyncLogs(r.data)).catch(() => setSyncLogs([])) }, [])
  useEffect(() => { api.get('/settings/').then((r) => setForm(r.data)).catch(() => setErrors({ detail: 'Couldn’t load settings.' })) }, [])

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setErrors({})
    setSaved(false)
    try {
      setForm((await api.patch('/settings/', form)).data)
      setSaved(true)
    } catch (err) {
      setErrors(fieldErrors(err))
    } finally {
      setBusy(false)
    }
  }

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  return (
    <>
      <PageHeader title="Settings" description="Office details for printed forms, and the Mother Dashboard sync history." />
      <div className="grid grid-cols-1 items-start gap-5 px-2 py-4 sm:px-6 sm:py-5 lg:grid-cols-[minmax(0,24rem)_minmax(0,1fr)]">
        {errors.detail && <p role="alert" className="field-error lg:col-span-2">{errors.detail}</p>}
        {form && (
          <form onSubmit={submit} noValidate className="panel space-y-4 p-5">
            {saved && <p role="status" className="rounded-md bg-success-soft px-3 py-2 text-sm text-success">Settings saved.</p>}
            <Field id="s-org" label="Organization" hint="e.g. the university or agency name. Leave blank to hide."
              value={form.organization_name} onChange={set('organization_name')} />
            <Field id="s-office" label="Office name" value={form.office_name} onChange={set('office_name')} />
            <Field id="s-address" label="Office address" value={form.office_address} onChange={set('office_address')} />
            <Field id="s-director" label="ICT Director" hint="Printed on the CONFIRMED signature line of every job order form. Filled in with the admin’s name; type another name to use it instead."
              value={form.ict_director_name} onChange={set('ict_director_name')} />
            <SubmitButton busy={busy}>Save settings</SubmitButton>
          </form>
        )}

        <section className="panel overflow-x-auto" aria-labelledby="sync-heading">
          <div className="border-b border-line px-5 py-3">
            <h2 id="sync-heading" className="font-semibold">Mother Dashboard sync</h2>
            <p className="mt-0.5 text-sm text-muted">Outbound only. The server address and key are set in the server’s .env file. Last 20 runs.</p>
          </div>
          <table className="table">
            <thead><tr><th scope="col">Started</th><th scope="col">Result</th><th scope="col">Attempts</th><th scope="col">Details</th></tr></thead>
            <tbody>
              {syncLogs === null ? <tr><td colSpan={4} className="py-6 text-center text-muted" role="status">Loading…</td></tr>
                : syncLogs.length === 0 ? <tr><td colSpan={4} className="py-6 text-center text-muted">No sync has run yet.</td></tr>
                  : syncLogs.map((l) => (
                    <tr key={l.id}>
                      <td className="whitespace-nowrap">{formatDateTime(l.started_at)}</td>
                      <td>
                        <span className={`badge ${l.status === 'SUCCESS' ? 'bg-success-soft text-success' : l.status === 'FAILED' ? 'bg-danger-soft text-danger' : 'bg-st-cancelled-bg text-st-cancelled'}`}>
                          {l.status.charAt(0) + l.status.slice(1).toLowerCase()}
                        </span>
                      </td>
                      <td className="tabular-nums">{l.attempts}</td>
                      <td className="text-muted">{l.error || (l.response_code && `HTTP ${l.response_code}`)}</td>
                    </tr>
                  ))}
            </tbody>
          </table>
        </section>
      </div>
    </>
  )
}
