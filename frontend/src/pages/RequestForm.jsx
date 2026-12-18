import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import api, { GENDER_LABELS, fieldErrors } from '../api'
import Combobox from '../components/Combobox'
import Field from '../components/Field'
import PageHeader from '../components/PageHeader'
import { PersonnelPicker, ResultFields } from '../components/RequestActions'
import SubmitButton from '../components/SubmitButton'

// Only what the IT Solutions Form asks for.
const BLANK = { client_name: '', department: '', client_gender: '', categories: [], other_service: '', description: '', time_to_accomplish: '' }
// A past job request also needs what the old form says about the finished job. Dates start blank: none is a safe guess.
const BLANK_PAST = { ...BLANK, tracking_no: '', date_received: '', personnel: [], work_performed: '', technical_findings: '', date_performed: '', date_returned: '', remarks: '' }
const isOther = (c) => c.name.trim().toLowerCase() === 'other'

/** New request, edit (with an :id), or `past`: a job already finished on paper, saved straight as Completed. */
export default function RequestForm({ past }) {
  const { id } = useParams()
  const navigate = useNavigate()
  const [form, setForm] = useState(id ? null : past ? BLANK_PAST : BLANK)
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
      const r = id ? await api.patch(`/requests/${id}/`, form) : await api.post(past ? '/requests/past/' : '/requests/', form)
      // The form can only be printed once IT personnel are assigned, so a new request opens its page.
      navigate(`/requests/${id || r.data.id}`, { replace: !!id })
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
      <PageHeader title={id ? `Edit ${tracking}` : past ? 'Add past job request' : 'New job request'}
        description={id ? 'Fix mistakes in the request details. Changes are logged.'
          : past ? 'For a job already finished on paper. It is saved as Completed and can’t be edited afterwards, so check it before saving.'
          : 'Enter the job request as written on the form. Then assign IT personnel from its page.'} />
      <div className="px-2 py-4 sm:px-6 sm:py-5">
        {errors.detail && <p role="alert" className="mb-4 max-w-4xl rounded-md border border-danger/30 bg-danger-soft px-3 py-2 text-sm text-danger">{errors.detail}</p>}
        {!form || !lookups ? (!errors.detail && <p className="text-sm text-muted" role="status">Loading…</p>) : (
          <form onSubmit={submit} noValidate className="max-w-4xl space-y-6">
            <fieldset className="panel grid grid-cols-1 gap-4 p-4 sm:grid-cols-2 sm:p-6">
              <legend className="float-left col-span-full mb-1 font-semibold">IT Solutions Form</legend>
              {past && field('tracking_no', 'Control no.', { maxLength: 20, autoFocus: true, hint: 'As written on the old form. Leave blank if it has none.' })}
              {past && field('date_received', 'Date received', { type: 'date', required: true, max: new Date().toLocaleDateString('en-CA') })}
              {field('client_name', 'Name', { required: true, autoFocus: !id && !past })}
              <Combobox id="department" label="Office/Unit" required placeholder="Type or pick an office or unit"
                options={options(lookups.departments, form.department)} value={form.department}
                onChange={(v) => setForm((f) => ({ ...f, department: v }))} error={errors.department} />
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
              <fieldset className="col-span-full" aria-describedby={errors.categories ? 'categories-error' : 'categories-hint'}>
                <legend className="label">Services<span className="text-danger" aria-hidden="true"> *</span></legend>
                <p id="categories-hint" className="hint mt-0 mb-2">Tick every service the request needs.</p>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {lookups.categories.filter((c) => (c.is_active || form.categories.includes(c.id)) && !isOther(c)).map((c) => {
                    const on = form.categories.includes(c.id)
                    return (
                      <label key={c.id} className={`flex min-h-11 cursor-pointer sm:min-h-10 items-center gap-2.5 rounded-lg border px-3 py-2 text-sm transition-colors
                        ${on ? 'border-brand bg-brand-soft font-medium' : 'border-line-strong/40 hover:bg-zebra'}`}>
                        <input type="checkbox" checked={on} onChange={() => toggleService(c.id)} className="size-4 shrink-0 accent-brand" />
                        {c.name}
                      </label>
                    )
                  })}
                  {lookups.categories.filter((c) => isOther(c) && (c.is_active || form.categories.includes(c.id))).map((c) => {
                    const on = form.categories.includes(c.id)
                    return ( // always last, like the paper form, with a blank to say what it is
                      <div key={c.id} className={`col-span-full flex min-h-10 items-center max-sm:flex-wrap max-sm:pb-3 gap-2.5 rounded-lg border px-3 py-1.5 text-sm transition-colors
                        ${on ? 'border-brand bg-brand-soft' : 'border-line-strong/40'}`}>
                        <label className={`flex shrink-0 cursor-pointer items-center gap-2.5 ${on ? 'font-medium' : ''}`}>
                          <input type="checkbox" checked={on} onChange={() => toggleService(c.id)} className="size-4 shrink-0 accent-brand" />
                          {c.name}, please specify:
                        </label>
                        <input type="text" className="input h-8 flex-1 bg-surface text-sm max-sm:h-11 max-sm:basis-full" maxLength={150} value={form.other_service}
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
              {field('description', 'Details', { as: 'textarea', rows: 4, required: true, className: 'col-span-full' })}
              {field('time_to_accomplish', 'Required period of time to accomplish', { placeholder: 'e.g. 3 days' })}
              {lookups.departments.length === 0 && (
                <p className="hint col-span-full">No offices or units yet. Ask the admin to add them under Offices.</p>
              )}
            </fieldset>

            {past && (
              <fieldset className="panel space-y-4 p-4 sm:p-6">
                <legend className="float-left mb-1 w-full font-semibold">Work done</legend>
                <div className="clear-both">
                  <PersonnelPicker past value={form.personnel} onChange={(personnel) => setForm((f) => ({ ...f, personnel }))} error={errors.personnel} />
                </div>
                <ResultFields past form={form} set={set} errors={errors} />
              </fieldset>
            )}

            <div className="flex gap-3">
              <SubmitButton busy={busy}>{id ? 'Save changes' : past ? 'Save past request' : 'Save and preview form'}</SubmitButton>
              <Link to={id ? `/requests/${id}` : '/requests'} className="btn btn-secondary">Cancel</Link>
            </div>
          </form>
        )}
      </div>
    </>
  )
}
