import { Pencil, Plus } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import api, { fieldErrors } from '../api'
import { useLiveTick } from '../live'
import Dialog from './Dialog'
import Field from './Field'
import PageHeader from './PageHeader'
import SubmitButton from './SubmitButton'

/**
 * Admin list + add/edit dialog for a simple lookup table (departments, categories).
 * `fields`: [{ key, label, required, hint }] shown as columns and form inputs.
 */
export default function LookupManager({ title, description, endpoint, noun, fields }) {
  const [rows, setRows] = useState(null)
  const [loadError, setLoadError] = useState(false)
  const [editing, setEditing] = useState(null)

  const load = useCallback(() => api.get(endpoint).then((r) => setRows(r.data)).catch(() => setLoadError(true)), [endpoint])
  const tick = useLiveTick()
  useEffect(() => { load() }, [load, tick])

  const onSaved = (saved) => {
    setRows((list) => (list.some((r) => r.id === saved.id) ? list.map((r) => (r.id === saved.id ? saved : r)) : [...list, saved]))
    setEditing(null)
  }

  const cols = fields.length + 2
  return (
    <>
      <PageHeader title={title} description={description}>
        <button type="button" className="btn btn-primary" onClick={() => setEditing({})}>
          <Plus size={16} aria-hidden="true" /> Add {noun}
        </button>
      </PageHeader>
      <div className="px-2 py-4 sm:px-6 sm:py-5">
        <div className="panel overflow-x-auto">
          <table className="table">
            <thead>
              <tr>
                {fields.map((f) => <th key={f.key} scope="col">{f.label}</th>)}
                <th scope="col">Status</th>
                <th scope="col"><span className="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody>
              {loadError ? (
                <tr><td colSpan={cols} className="py-10 text-center" role="alert">
                  Couldn't load the list.{' '}
                  <button type="button" className="cursor-pointer font-semibold text-brand underline"
                    onClick={() => { setLoadError(false); load() }}>Try again</button>
                </td></tr>
              ) : rows === null ? (
                <tr><td colSpan={cols} className="py-10 text-center text-muted" role="status">Loading…</td></tr>
              ) : rows.length === 0 ? (
                <tr><td colSpan={cols} className="py-10 text-center text-muted">Nothing here yet. Add the first {noun}.</td></tr>
              ) : rows.map((row) => (
                <tr key={row.id}>
                  {fields.map((f, i) => <td key={f.key} className={i === 0 ? 'font-medium' : ''}>{row[f.key] || '—'}</td>)}
                  <td>
                    {row.is_active
                      ? <span className="badge bg-success-soft text-success">Active</span>
                      : <span className="badge bg-st-cancelled-bg text-st-cancelled">Inactive</span>}
                  </td>
                  <td className="text-right max-sm:sticky max-sm:right-0 max-sm:bg-surface max-sm:px-0">
                    <button type="button" className="btn btn-ghost px-3" onClick={() => setEditing(row)}
                      aria-label={`Edit ${row[fields[0].key]}`}>
                      <Pencil size={15} aria-hidden="true" /> <span className="max-sm:hidden">Edit</span>
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {editing && <LookupDialog row={editing} endpoint={endpoint} noun={noun} fields={fields}
        onClose={() => setEditing(null)} onSaved={onSaved} />}
    </>
  )
}

function LookupDialog({ row, endpoint, noun, fields, onClose, onSaved }) {
  const isNew = !row.id
  const [form, setForm] = useState({ ...Object.fromEntries(fields.map((f) => [f.key, ''])), is_active: true, ...row })
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState(false)

  const submit = async () => {
    setBusy(true)
    setErrors({})
    try {
      const r = isNew ? await api.post(endpoint, form) : await api.patch(`${endpoint}${row.id}/`, form)
      onSaved(r.data)
    } catch (err) {
      setErrors(fieldErrors(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog title={isNew ? `Add ${noun}` : `Edit ${row[fields[0].key]}`} onClose={onClose} onSubmit={submit}
      footer={<SubmitButton busy={busy}>{isNew ? `Add ${noun}` : 'Save changes'}</SubmitButton>}>
      <div className="space-y-4">
        {errors.detail && <p role="alert" className="field-error">{errors.detail}</p>}
        {fields.map((f, i) => (
          <Field key={f.key} id={`l-${f.key}`} label={f.label} required={f.required} hint={f.hint} autoFocus={i === 0}
            value={form[f.key]} error={errors[f.key]} onChange={(e) => setForm({ ...form, [f.key]: e.target.value })} />
        ))}
        {!isNew && (
          <div>
            <label className="flex items-center gap-2 text-sm font-medium">
              <input type="checkbox" className="size-4 accent-brand" checked={form.is_active}
                onChange={(e) => setForm({ ...form, is_active: e.target.checked })} aria-describedby="l-active-help" />
              Active
            </label>
            <p id="l-active-help" className="hint">When inactive, it can’t be picked on new requests. Old requests keep it.</p>
          </div>
        )}
      </div>
    </Dialog>
  )
}
