import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import api, { GENDER_LABELS, fieldErrors } from '../api'
import Field from '../components/Field'
import PageHeader from '../components/PageHeader'
import SubmitButton from '../components/SubmitButton'

// Only what the IT Solutions Form asks for.
const BLANK = { client_name: '', department: '', client_gender: '', categories: [], other_service: '', description: '', time_to_accomplish: '' }
const isOther = (c) => c.name.trim().toLowerCase() === 'other'

export default function RequestForm() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [form, setForm] = useState(id ? null : BLANK)
  const [tracking, setTracking] = useState('')
  const [lookups, setLookups] = useState(null)
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    Promise.all([api.get('/departments/'), api.get('/categories/'), id && api.get(`/requests/${id}/`)])
      .then(([d, c, r]) => {
        setLookups({ departments: d.data, categories: c.data })
        if (r) {
          setForm(Object.fromEntries(Object.keys(BLANK).map((k) => [k, r.data[k] ?? ''])))
          setTracking(r.data.tracking_no)
        }
      })
      .catch(() => setErrors({ detail: 'Couldn’t load the form. Reload the page to try again.' }))
  }, [id])

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const toggleService = (cid) => setForm({
    ...form, categories: form.categories.includes(cid) ? form.categories.filter((c) => c !== cid) : [...form.categories, cid],
  })

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setErrors({})
    try {
      const r = id ? await api.patch(`/requests/${id}/`, form) : await api.post('/requests/', form)
      // A new request goes straight to its pre-filled IT Solutions Form for printing.
      navigate(id ? `/requests/${id}` : `/requests/${r.data.id}/print`, { replace: !!id })
    } catch (err) {
      setErrors(fieldErrors(err))
      window.scrollTo({ top: 0 })
    } finally {
      setBusy(false)
    }
  }

  // Inactive options stay visible only when the request already uses them.
  const options = (list, current) => list.filter((o) => o.is_active || String(o.id) === String(current))
  const field = (k, label, props = {}) => (
    <Field id={k} label={label} value={form[k]} onChange={set(k)} error={errors[k]} {...props} />
  )

  return (
    <>
      <PageHeader title={id ? `Edit ${tracking}` : 'New job request'}
        description={id ? 'Fix mistakes in the request details. Changes are logged.'
          : 'Enter the job request as written on the form. It goes to the admin for approval.'} />
      <div className="px-6 py-5">
        {errors.detail && <p role="alert" className="mb-4 max-w-4xl rounded-md border border-danger/30 bg-danger-soft px-3 py-2 text-sm text-danger">{errors.detail}</p>}
        {!form || !lookups ? (!errors.detail && <p className="text-sm text-muted" role="status">Loading…</p>) : (
          <form onSubmit={submit} noValidate className="max-w-4xl space-y-6">
            <fieldset className="panel grid grid-cols-2 gap-4 p-6">
              <legend className="float-left col-span-2 mb-1 font-semibold">IT Solutions Form</legend>
              {field('client_name', 'Name', { required: true, autoFocus: !id })}
              <Field as="select" id="department" label="Office/Unit" required value={form.department}
                onChange={set('department')} error={errors.department}>
                <option value="">Select office or unit</option>
                {options(lookups.departments, form.department).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </Field>
              <fieldset aria-describedby={errors.client_gender ? 'client_gender-error' : undefined}>
                <legend className="label">Gender<span className="text-danger" aria-hidden="true"> *</span></legend>
                <div className="flex h-11 items-center gap-6">
                  {Object.entries(GENDER_LABELS).map(([k, v]) => (
                    <label key={k} className="inline-flex items-center gap-2 text-sm">
                      <input type="radio" name="client_gender" value={k} checked={form.client_gender === k}
                        onChange={set('client_gender')} required className="size-4 accent-brand" /> {v}
                    </label>
                  ))}
                </div>
                {errors.client_gender && <p id="client_gender-error" className="field-error">{errors.client_gender}</p>}
              </fieldset>
              <fieldset className="col-span-2" aria-describedby={errors.categories ? 'categories-error' : 'categories-hint'}>
                <legend className="label">Services<span className="text-danger" aria-hidden="true"> *</span></legend>
                <p id="categories-hint" className="hint mt-0 mb-2">Tick every service the request needs.</p>
                <div className="grid grid-cols-3 gap-2">
                  {lookups.categories.filter((c) => (c.is_active || form.categories.includes(c.id)) && !isOther(c)).map((c) => {
                    const on = form.categories.includes(c.id)
                    return (
                      <label key={c.id} className={`flex min-h-10 cursor-pointer items-center gap-2.5 rounded-lg border px-3 py-2 text-sm transition-colors
                        ${on ? 'border-brand bg-brand-soft font-medium' : 'border-line-strong/40 hover:bg-zebra'}`}>
                        <input type="checkbox" checked={on} onChange={() => toggleService(c.id)} className="size-4 shrink-0 accent-brand" />
                        {c.name}
                      </label>
                    )
                  })}
                  {lookups.categories.filter((c) => isOther(c) && (c.is_active || form.categories.includes(c.id))).map((c) => {
                    const on = form.categories.includes(c.id)
                    return ( // always last, like the paper form, with a blank to say what it is
                      <div key={c.id} className={`col-span-3 flex min-h-10 items-center gap-2.5 rounded-lg border px-3 py-1.5 text-sm transition-colors
                        ${on ? 'border-brand bg-brand-soft' : 'border-line-strong/40'}`}>
                        <label className={`flex shrink-0 cursor-pointer items-center gap-2.5 ${on ? 'font-medium' : ''}`}>
                          <input type="checkbox" checked={on} onChange={() => toggleService(c.id)} className="size-4 shrink-0 accent-brand" />
                          {c.name}, please specify:
                        </label>
                        <input type="text" className="input h-8 flex-1 bg-surface text-sm" maxLength={150} value={form.other_service}
                          aria-label="Other service, please specify" aria-invalid={!!errors.other_service}
                          aria-describedby={errors.other_service ? 'other_service-error' : undefined}
                          placeholder="e.g. CCTV check"
                          onChange={(e) => setForm({ ...form, other_service: e.target.value,
                            categories: e.target.value.trim() && !on ? [...form.categories, c.id] : form.categories })} />
                      </div>
                    )
                  })}
                </div>
                {errors.categories && <p id="categories-error" role="alert" className="field-error">{errors.categories}</p>}
                {errors.other_service && <p id="other_service-error" role="alert" className="field-error">{errors.other_service}</p>}
              </fieldset>
              {field('description', 'Details', { as: 'textarea', rows: 4, required: true, className: 'col-span-2' })}
              {field('time_to_accomplish', 'Required period of time to accomplish', { placeholder: 'e.g. 3 days' })}
              {lookups.departments.length === 0 && (
                <p className="hint col-span-2">No offices or units yet. Ask the admin to add them under Offices.</p>
              )}
            </fieldset>

            <div className="flex gap-3">
              <SubmitButton busy={busy}>{id ? 'Save changes' : 'Save and preview form'}</SubmitButton>
              <Link to={id ? `/requests/${id}` : '/requests'} className="btn btn-secondary">Cancel</Link>
            </div>
          </form>
        )}
      </div>
    </>
  )
}
