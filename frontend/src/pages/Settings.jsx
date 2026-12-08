import { useEffect, useState } from 'react'
import api, { fieldErrors } from '../api'
import Field from '../components/Field'
import PageHeader from '../components/PageHeader'
import SubmitButton from '../components/SubmitButton'

export default function Settings() {
  const [form, setForm] = useState(null)
  const [errors, setErrors] = useState({})
  const [saved, setSaved] = useState(false)
  const [busy, setBusy] = useState(false)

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
      <PageHeader title="Settings" description="Office details printed on the job order." />
      <div className="p-8">
        {errors.detail && <p role="alert" className="field-error mb-4">{errors.detail}</p>}
        {form && (
          <form onSubmit={submit} noValidate className="panel max-w-2xl space-y-4 p-6">
            {saved && <p role="status" className="rounded-md bg-success-soft px-3 py-2 text-sm text-success">Settings saved.</p>}
            <Field id="s-org" label="Organization" hint="e.g. the university or agency name. Leave blank to hide."
              value={form.organization_name} onChange={set('organization_name')} />
            <Field id="s-office" label="Office name" value={form.office_name} onChange={set('office_name')} />
            <Field id="s-address" label="Office address" value={form.office_address} onChange={set('office_address')} />
            <SubmitButton busy={busy}>Save settings</SubmitButton>
          </form>
        )}
      </div>
    </>
  )
}
