import { LoaderCircle } from 'lucide-react'
import { useState } from 'react'
import api, { ROLE_LABELS, fieldErrors } from '../api'
import { useAuth } from '../auth'
import Field from '../components/Field'
import PageHeader from '../components/PageHeader'

const EMPTY = { current_password: '', new_password: '', confirm: '' }

export default function Account() {
  const { user } = useAuth()
  const [form, setForm] = useState(EMPTY)
  const [errors, setErrors] = useState({})
  const [saved, setSaved] = useState(false)
  const [busy, setBusy] = useState(false)

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setSaved(false)
    if (form.new_password !== form.confirm) return setErrors({ confirm: 'The new passwords do not match.' })
    setBusy(true)
    setErrors({})
    try {
      await api.post('/auth/password/', { current_password: form.current_password, new_password: form.new_password })
      setForm(EMPTY)
      setSaved(true)
    } catch (err) {
      setErrors(fieldErrors(err))
    } finally {
      setBusy(false)
    }
  }

  const field = (k, label, autoComplete) => (
    <Field id={k} label={label} type="password" autoComplete={autoComplete} value={form[k]} onChange={set(k)} error={errors[k]} />
  )

  return (
    <>
      <PageHeader title="My account" />
      <div className="grid grid-cols-1 items-start md:grid-cols-2 gap-5 px-2 py-4 sm:px-6 sm:py-5">
        <section className="panel p-4 sm:p-6" aria-labelledby="profile-heading">
          <h2 id="profile-heading" className="font-semibold">Profile</h2>
          <dl className="mt-4 space-y-3 text-sm">
            {[['Name', user.full_name], ['Username', user.username], ['Role', ROLE_LABELS[user.role]],
              ['Position', user.position], ['Contact no.', user.contact_no]].map(([k, v]) => (
              <div key={k} className="grid grid-cols-3 gap-2">
                <dt className="text-muted">{k}</dt>
                <dd className="col-span-2">{v || '—'}</dd>
              </div>
            ))}
          </dl>
          <p className="hint mt-4">Ask the admin to correct any of these details.</p>
        </section>

        <form onSubmit={submit} className="panel space-y-4 p-4 sm:p-6" noValidate aria-labelledby="password-heading">
          <h2 id="password-heading" className="font-semibold">Change password</h2>
          {saved && <p role="status" className="rounded-md bg-success-soft px-3 py-2 text-sm text-success">Password changed.</p>}
          {errors.detail && <p role="alert" className="field-error">{errors.detail}</p>}
          {field('current_password', 'Current password', 'current-password')}
          {field('new_password', 'New password', 'new-password')}
          {field('confirm', 'Confirm new password', 'new-password')}
          <p className="hint">At least 8 characters, not all numbers, and not a common password.</p>
          <button type="submit" className="btn btn-primary"
            disabled={busy || !form.current_password || !form.new_password || !form.confirm}>
            {busy && <LoaderCircle size={16} className="animate-spin" aria-hidden="true" />}
            Change password
          </button>
        </form>
      </div>
    </>
  )
}
