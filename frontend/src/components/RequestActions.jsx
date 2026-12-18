import { useEffect, useState } from 'react'
import api, { fieldErrors } from '../api'
import Dialog from './Dialog'
import Field from './Field'
import SubmitButton from './SubmitButton'

const today = () => new Date().toLocaleDateString('en-CA') // YYYY-MM-DD in local time

// Server decides which actions the user has (job.actions); this only says how each one looks and asks.
export const ACTIONS = {
  assign: { label: 'Assign personnel', style: 'btn-primary', kind: 'personnel', url: 'assign' },
  start: { label: 'Start job', style: 'btn-primary', kind: 'confirm', url: 'start' },
  encode_result: { label: 'Update form', style: 'btn-primary', kind: 'result', url: 'encode-result' },
  resume: { label: 'Resume job', style: 'btn-primary', kind: 'personnel', url: 'resume' },
  set_personnel: { label: 'Change personnel', style: 'btn-secondary', kind: 'personnel', url: 'set-personnel' },
  finish: { label: 'Finished', style: 'btn-primary', kind: 'reason', url: 'finish' },
  disapprove: { label: 'Disapprove', style: 'btn-secondary text-danger', kind: 'reason', url: 'disapprove' },
  disapprove_job: { label: 'Disapprove', style: 'btn-secondary text-danger', kind: 'reason', url: 'disapprove-job' },
  close_unresolved: { label: 'Close unresolved', style: 'btn-secondary text-danger', kind: 'reason', url: 'close-unresolved' },
}

const COPY = {
  disapprove: { title: 'Disapprove request', submit: 'Disapprove', note: 'Reject this request. This is final; a disapproved request can’t be resubmitted.' },
  assign: { title: 'Assign IT personnel', submit: 'Assign' },
  start: { title: 'Start job', submit: 'Start job' },
  encode_result: { title: 'Update form', submit: 'Save result', note: 'Record what the IT personnel wrote on the returned form.' },
  resume: { title: 'Resume job', submit: 'Resume job', note: 'The part is available. This starts a new assignment cycle.' },
  set_personnel: { title: 'Change personnel', submit: 'Save personnel', note: 'The status stays the same. The change is logged.' },
  disapprove_job: { title: 'Disapprove job', submit: 'Disapprove', note: 'Stop this job and reject the request. This is final. Tell the IT personnel to stop work.' },
  finish: { title: 'Mark as finished', submit: 'Mark as finished', field: 'Remarks', note: 'Use this when the recommendation was carried out without sending IT personnel again. The job becomes Completed.' },
  close_unresolved: { title: 'Close unresolved', submit: 'Close unresolved', note: 'Use this when the job can’t go ahead, e.g. the part was denied. This is final.' },
}

export default function ActionDialog({ action, job, onClose, onDone }) {
  const { kind, url } = ACTIONS[action]
  const copy = COPY[action]
  const current = job.assignments.at(-1)
  const [form, setForm] = useState(() => ({
    remarks: '', reason: '', part_available_at: today(), outcome: 'COMPLETED',
    work_performed: '', technical_findings: '', recommendation: '', date_performed: today(), date_returned: today(),
    personnel: action === 'set_personnel' ? current.personnel.filter((p) => !p.removed_at).map((p) => p.id) : [],
  }))
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const destructive = ACTIONS[action].style.includes('danger')

  const submit = async () => {
    setBusy(true)
    setErrors({})
    const body = {
      reason: { reason: form.reason },
      personnel: action === 'resume' ? { personnel: form.personnel, part_available_at: form.part_available_at } : { personnel: form.personnel },
      confirm: {},
      result: Object.fromEntries(['outcome', 'work_performed', 'technical_findings', 'recommendation', 'date_performed', 'date_returned', 'remarks'].map((k) => [k, form[k]])),
    }[kind]
    try {
      const r = await api.post(`/requests/${job.id}/${url}/`, body)
      onDone(r.data)
    } catch (err) {
      setErrors(fieldErrors(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog title={`${copy.title}: ${job.tracking_no}`} onClose={onClose} onSubmit={submit} wide={kind === 'result'} closeLabel={copy.close}
      footer={<SubmitButton busy={busy} className={destructive ? 'bg-danger text-paper hover:bg-danger/90' : 'btn-primary'}>{copy.submit}</SubmitButton>}>
      <div className="space-y-4">
        {copy.note && <p className="text-sm text-muted">{copy.note}</p>}
        {errors.detail && <p role="alert" className="field-error">{errors.detail}</p>}
        {kind === 'confirm' && (
          <p>Start the job for <strong>{current.personnel.filter((p) => !p.removed_at).map((p) => p.full_name).join(', ')}</strong>?
            <span className="mt-2 block text-sm text-muted">It moves to In progress and now is recorded as the date released.</span></p>
        )}
        {kind === 'reason' && <Field as="textarea" id="a-reason" label={copy.field || 'Reason'} required rows={3} value={form.reason} onChange={set('reason')} error={errors.reason} autoFocus />}
        {kind === 'personnel' && (
          <>
            {action === 'resume' && (
              <Field type="date" id="a-part" label="Date the part became available" required max={today()}
                value={form.part_available_at} onChange={set('part_available_at')} error={errors.part_available_at} />
            )}
            <PersonnelPicker jobId={job.id} value={form.personnel} onChange={(personnel) => setForm({ ...form, personnel })} error={errors.personnel} />
          </>
        )}
        {kind === 'result' && <ResultFields form={form} set={set} errors={errors} />}
      </div>
    </Dialog>
  )
}

/** `past`: everyone who may have done an old job, also busy or deactivated personnel. */
export function PersonnelPicker({ jobId, past, value, onChange, error }) {
  const [people, setPeople] = useState(null)
  useEffect(() => { api.get('/personnel/', { params: past ? { past: 1 } : { job: jobId } }).then((r) => setPeople(r.data)).catch(() => setPeople([])) }, [jobId, past])
  const toggle = (id) => onChange(value.includes(id) ? value.filter((v) => v !== id) : [...value, id])

  return (
    <fieldset aria-describedby={error ? 'a-personnel-error' : undefined}>
      <legend className="label">IT personnel <span className="font-normal text-muted">{past ? '(everyone who did the job)' : '(one or more; anyone already on an assigned or in-progress job isn’t listed)'}</span></legend>
      {people === null ? <p className="text-sm text-muted" role="status">Loading personnel…</p>
        : people.length === 0 ? <p className="text-sm text-muted">{past ? 'No IT personnel yet. Ask the admin to add them under Users.' : 'No free IT personnel: everyone is on an assigned or in-progress job, or none have been added under Users.'}</p>
          : (
            <div className="grid max-h-64 grid-cols-1 gap-2 sm:grid-cols-2 overflow-y-auto">
              {people.map((p) => (
                <label key={p.id} className={`flex cursor-pointer items-start gap-2 rounded-md border px-3 py-2 text-sm ${value.includes(p.id) ? 'border-brand bg-brand-soft' : 'border-line hover:bg-paper'}`}>
                  <input type="checkbox" className="mt-0.5 size-4 accent-brand" checked={value.includes(p.id)} onChange={() => toggle(p.id)} />
                  <span>
                    <span className="block font-medium">{p.full_name}</span>
                    {p.position && <span className="block text-muted">{p.position}</span>}
                  </span>
                </label>
              ))}
            </div>
          )}
      {error && <p id="a-personnel-error" className="field-error">{error}</p>}
    </fieldset>
  )
}

/** `past`: an old job that is always Completed, so no outcome to pick. */
export function ResultFields({ form, set, errors, past }) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
      {!past && <fieldset className="col-span-full">
        <legend className="label">Outcome on the returned form</legend>
        <div className="flex gap-3 max-sm:flex-col">
          {[['COMPLETED', 'Completed', 'The job is done.'], ['FOR_RECOMMENDATION', 'For recommendation', 'Can’t finish yet, e.g. a part is needed.']].map(([v, l, d]) => (
            <label key={v} className={`flex flex-1 cursor-pointer items-start gap-2 rounded-md border px-3 py-2 text-sm ${form.outcome === v ? 'border-brand bg-brand-soft' : 'border-line'}`}>
              <input type="radio" name="outcome" value={v} checked={form.outcome === v} onChange={set('outcome')} className="mt-0.5 accent-brand" />
              <span><span className="block font-medium">{l}</span><span className="block text-muted">{d}</span></span>
            </label>
          ))}
        </div>
      </fieldset>}
      <Field as="textarea" id="r-work" label={past ? 'Work performed (optional)' : 'Work performed'} required={!past} rows={3} className="col-span-full" value={form.work_performed} onChange={set('work_performed')} error={errors.work_performed} />
      <Field as="textarea" id="r-findings" label={past ? 'Technical findings (optional)' : 'Technical findings'} required={!past} rows={3} className="col-span-full" value={form.technical_findings} onChange={set('technical_findings')} error={errors.technical_findings} />
      {form.outcome === 'FOR_RECOMMENDATION' && (
        <Field as="textarea" id="r-rec" label="Recommendation (part or action needed)" required rows={2} className="col-span-full" value={form.recommendation} onChange={set('recommendation')} error={errors.recommendation} />
      )}
      <Field type="date" id="r-performed" label="Date performed" required max={today()} value={form.date_performed} onChange={set('date_performed')} error={errors.date_performed} />
      <Field type="date" id="r-returned" label="Date returned" required max={today()} value={form.date_returned} onChange={set('date_returned')} error={errors.date_returned} />
      <Field as="textarea" id="r-remarks" label="Remarks (optional)" rows={2} className="col-span-full" value={form.remarks} onChange={set('remarks')} error={errors.remarks} />
    </div>
  )
}
