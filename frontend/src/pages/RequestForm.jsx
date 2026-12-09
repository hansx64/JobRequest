import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import api, { GENDER_LABELS, PRIORITY_LABELS, fieldErrors } from '../api'
import Field from '../components/Field'
import PageHeader from '../components/PageHeader'
import SubmitButton from '../components/SubmitButton'

const BLANK = {
  client_name: '', client_gender: '', client_position: '', client_contact: '', department: '', category: '',
  priority: 'NORMAL', description: '', time_to_accomplish: '', equipment_type: '', equipment_brand_model: '', serial_no: '', property_no: '',
}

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
          : 'Encode the request as written on the form. It goes to the admin for approval.'} />
      <div className="p-8">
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
                <div className="flex h-9 items-center gap-6">
                  {Object.entries(GENDER_LABELS).map(([k, v]) => (
                    <label key={k} className="inline-flex items-center gap-2 text-sm">
                      <input type="radio" name="client_gender" value={k} checked={form.client_gender === k}
                        onChange={set('client_gender')} required className="size-4 accent-brand" /> {v}
                    </label>
                  ))}
                </div>
                {errors.client_gender && <p id="client_gender-error" className="field-error">{errors.client_gender}</p>}
              </fieldset>
              <Field as="select" id="category" label="Service" required value={form.category}
                onChange={set('category')} error={errors.category}>
                <option value="">Select service</option>
                {options(lookups.categories, form.category).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Field>
              {field('description', 'Details', { as: 'textarea', rows: 4, required: true, className: 'col-span-2' })}
              {field('time_to_accomplish', 'Required period of time to accomplish', { placeholder: 'e.g. 3 days' })}
              {lookups.departments.length === 0 && (
                <p className="hint col-span-2">No offices or units yet. Ask the admin to add them under Departments.</p>
              )}
            </fieldset>

            <fieldset className="panel grid grid-cols-3 gap-4 p-6">
              <legend className="float-left col-span-3 mb-1 font-semibold">
                Other details <span className="font-normal text-muted">(not printed on the form)</span>
              </legend>
              {field('client_position', 'Position')}
              {field('client_contact', 'Contact no.', { inputMode: 'tel' })}
              <Field as="select" id="priority" label="Priority" required value={form.priority}
                onChange={set('priority')} error={errors.priority}>
                {Object.entries(PRIORITY_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </Field>
            </fieldset>

            <fieldset className="panel grid grid-cols-2 gap-4 p-6">
              <legend className="float-left col-span-2 mb-1 font-semibold">
                Equipment <span className="font-normal text-muted">(optional, not printed)</span>
              </legend>
              {field('equipment_type', 'Type', { placeholder: 'e.g. Desktop, printer' })}
              {field('equipment_brand_model', 'Brand / model')}
              {field('serial_no', 'Serial no.')}
              {field('property_no', 'Property no.')}
            </fieldset>

            <div className="flex gap-3">
              <SubmitButton busy={busy}>{id ? 'Save changes' : 'Encode and preview form'}</SubmitButton>
              <Link to={id ? `/requests/${id}` : '/requests'} className="btn btn-secondary">Cancel</Link>
            </div>
          </form>
        )}
      </div>
    </>
  )
}
