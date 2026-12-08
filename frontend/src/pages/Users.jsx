import { LoaderCircle, Pencil, Plus, Search, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import api, { ROLE_LABELS, fieldErrors } from '../api'
import { useAuth } from '../auth'
import Field from '../components/Field'
import PageHeader from '../components/PageHeader'

const BLANK = { username: '', full_name: '', position: '', contact_no: '', role: 'FRONT_DESK', is_active: true, password: '' }

const formatDate = (iso) =>
  iso ? new Date(iso).toLocaleString('en-PH', { dateStyle: 'medium', timeStyle: 'short' }) : 'Never'

export default function Users() {
  const { user: me, setUser } = useAuth()
  const [users, setUsers] = useState(null)
  const [loadError, setLoadError] = useState(false)
  const [query, setQuery] = useState('')
  const [role, setRole] = useState('')
  const [editing, setEditing] = useState(null) // null = closed, {} = new user, user object = edit

  const load = () => {
    // shortcut: loads every user and filters in the browser; add server paging if the office passes ~500 accounts.
    api.get('/users/').then((r) => setUsers(r.data)).catch(() => setLoadError(true))
  }
  useEffect(load, [])

  const q = query.trim().toLowerCase()
  const shown = (users || []).filter((u) =>
    (!role || u.role === role) && (!q || `${u.full_name} ${u.username} ${u.position}`.toLowerCase().includes(q)))

  const onSaved = (saved) => {
    if (saved.id === me.id) setUser(saved)
    setUsers((list) => (list.some((u) => u.id === saved.id) ? list.map((u) => (u.id === saved.id ? saved : u)) : [...list, saved]))
    setEditing(null)
  }

  return (
    <>
      <PageHeader title="Users" description="Accounts for the admin, front desk staff and IT personnel. Users are deactivated, never deleted.">
        <button type="button" className="btn btn-primary" onClick={() => setEditing({})}>
          <Plus size={16} aria-hidden="true" /> Add user
        </button>
      </PageHeader>

      <div className="p-8">
        <div className="mb-4 flex gap-3">
          <div className="relative w-80">
            <Search size={16} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-muted" aria-hidden="true" />
            <input type="search" className="input pl-9" placeholder="Search name, username or position"
              aria-label="Search users" value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
          <select className="input w-48" aria-label="Filter by role" value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="">All roles</option>
            {Object.entries(ROLE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </div>

        <div className="panel overflow-x-auto">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Name</th>
                <th scope="col">Position</th>
                <th scope="col">Role</th>
                <th scope="col">Contact no.</th>
                <th scope="col">Status</th>
                <th scope="col">Last sign-in</th>
                <th scope="col"><span className="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody>
              {loadError ? (
                <tr><td colSpan={7} className="py-10 text-center" role="alert">
                  Couldn't load users.{' '}
                  <button type="button" className="cursor-pointer font-semibold text-brand underline"
                    onClick={() => { setLoadError(false); setUsers(null); load() }}>Try again</button>
                </td></tr>
              ) : users === null ? (
                <tr><td colSpan={7} className="py-10 text-center text-muted" role="status">Loading users…</td></tr>
              ) : shown.length === 0 ? (
                <tr><td colSpan={7} className="py-10 text-center text-muted">
                  {users.length ? 'No users match these filters.' : 'No users yet. Add the first one.'}
                </td></tr>
              ) : shown.map((u) => (
                <tr key={u.id}>
                  <td>
                    <p className="font-medium">{u.full_name}</p>
                    <p className="text-muted">{u.username}</p>
                  </td>
                  <td>{u.position || '—'}</td>
                  <td>{ROLE_LABELS[u.role]}</td>
                  <td className="tabular-nums">{u.contact_no || '—'}</td>
                  <td>
                    {u.is_active
                      ? <span className="badge bg-success-soft text-success">Active</span>
                      : <span className="badge bg-st-cancelled-bg text-st-cancelled">Inactive</span>}
                  </td>
                  <td className="whitespace-nowrap text-muted">{formatDate(u.last_login)}</td>
                  <td className="text-right">
                    <button type="button" className="btn btn-ghost h-8 px-2.5" onClick={() => setEditing(u)}
                      aria-label={`Edit ${u.full_name}`}>
                      <Pencil size={15} aria-hidden="true" /> Edit
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {editing && <UserDialog user={editing} onClose={() => setEditing(null)} onSaved={onSaved} />}
    </>
  )
}

function UserDialog({ user, onClose, onSaved }) {
  const { user: me } = useAuth()
  const isNew = !user.id
  const isSelf = user.id === me.id
  const ref = useRef(null)
  const [form, setForm] = useState(isNew ? BLANK : { ...BLANK, ...user, password: '' })
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => ref.current.showModal(), [])

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setErrors({})
    const { password, ...rest } = form
    const body = password ? form : rest
    try {
      const r = isNew ? await api.post('/users/', body) : await api.patch(`/users/${user.id}/`, body)
      onSaved(r.data)
    } catch (err) {
      setErrors(fieldErrors(err))
    } finally {
      setBusy(false)
    }
  }

  const field = (k, label, props = {}, hint) => (
    <Field id={`u-${k}`} label={label} value={form[k]} onChange={set(k)} error={errors[k]} hint={hint} {...props} />
  )

  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby="user-dialog-title"
      className="m-auto w-full max-w-xl rounded-lg bg-surface p-0 text-ink shadow-xl backdrop:bg-nav/50">
      <form onSubmit={submit} noValidate>
        <div className="flex items-center justify-between border-b border-line px-6 py-4">
          <h2 id="user-dialog-title" className="text-lg font-semibold">{isNew ? 'Add user' : `Edit ${user.full_name}`}</h2>
          <button type="button" onClick={onClose} className="btn btn-ghost size-8 px-0 text-muted" aria-label="Close">
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        <div className="grid grid-cols-2 gap-4 px-6 py-5">
          {errors.detail && <p role="alert" className="field-error col-span-2">{errors.detail}</p>}
          {field('full_name', 'Full name', { required: true, autoFocus: true })}
          {field('username', 'Username', { required: true, autoComplete: 'off' })}
          {field('position', 'Position')}
          {field('contact_no', 'Contact no.', { inputMode: 'tel' })}

          <div>
            <label htmlFor="u-role" className="label">Role</label>
            <select id="u-role" className="input" value={form.role} onChange={set('role')} disabled={isSelf}
              aria-invalid={!!errors.role} aria-describedby="u-role-help">
              {Object.entries(ROLE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
            <p id="u-role-help" className={errors.role ? 'field-error' : 'hint'}>
              {errors.role || (isSelf ? 'You can’t change your own role.' : 'Decides what this person can see and do.')}
            </p>
          </div>

          {field('password', isNew ? 'Password' : 'New password', { type: 'password', autoComplete: 'new-password', required: isNew },
            isNew ? 'At least 8 characters. Give it to the user in person.' : 'Leave blank to keep the current password.')}

          {!isNew && (
            <div className="col-span-2">
              <label className="flex items-center gap-2 text-sm font-medium">
                <input type="checkbox" className="size-4 accent-brand" checked={form.is_active} onChange={set('is_active')}
                  disabled={isSelf} aria-describedby="u-active-help" />
                Active account
              </label>
              <p id="u-active-help" className={errors.is_active ? 'field-error' : 'hint'}>
                {errors.is_active || (isSelf ? 'You can’t deactivate your own account.' : 'Inactive users can’t sign in. Their records stay.')}
              </p>
            </div>
          )}
        </div>

        <div className="flex justify-end gap-3 border-t border-line px-6 py-4">
          <button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy && <LoaderCircle size={16} className="animate-spin" aria-hidden="true" />}
            {isNew ? 'Add user' : 'Save changes'}
          </button>
        </div>
      </form>
    </dialog>
  )
}
