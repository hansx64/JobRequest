import { Pencil, Plus, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import api, { ROLE_LABELS, fieldErrors, formatDateTime } from '../api'
import { useLiveTick } from '../live'
import { useAuth } from '../auth'
import Dialog from '../components/Dialog'
import Field from '../components/Field'
import PageHeader from '../components/PageHeader'
import SubmitButton from '../components/SubmitButton'

const BLANK = { username: '', first_name: '', middle_name: '', last_name: '', position: '', contact_no: '', role: 'FRONT_DESK', is_active: true, password: '' }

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
  const tick = useLiveTick()
  useEffect(load, [tick])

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

      <div className="px-2 py-4 sm:px-6 sm:py-5">
        <div className="mb-4 flex flex-wrap gap-3">
          <div className="relative w-full sm:w-80">
            <Search size={16} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-muted" aria-hidden="true" />
            <input type="search" className="input pl-9" placeholder="Search name, username or position"
              aria-label="Search users" value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
          <select className="input sm:w-48" aria-label="Filter by role" value={role} onChange={(e) => setRole(e.target.value)}>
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
                  <td className="whitespace-nowrap text-muted">{u.last_login ? formatDateTime(u.last_login) : 'Never'}</td>
                  <td className="text-right max-sm:sticky max-sm:right-0 max-sm:bg-surface max-sm:px-0">
                    <button type="button" className="btn btn-ghost px-3" onClick={() => setEditing(u)}
                      aria-label={`Edit ${u.full_name}`}>
                      <Pencil size={15} aria-hidden="true" /> <span className="max-sm:hidden">Edit</span>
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

const showIt = (el) => el?.scrollIntoView({ block: 'nearest' }) // the form scrolls: bring the notice into view

function UserDialog({ user, onClose, onSaved }) {
  const { user: me } = useAuth()
  const isNew = !user.id
  const isSelf = user.id === me.id
  const [form, setForm] = useState(isNew ? BLANK : { ...BLANK, ...user, password: '' })
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState(false)

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  const isStaff = (u) => u.is_active && ['ADMIN', 'FRONT_DESK'].includes(u.role)
  const losesBoard = !isNew && isStaff(user) && !isStaff(form) // they know the big screen link, so the server replaces it

  const submit = async () => {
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
    <Dialog title={isNew ? 'Add user' : `Edit ${user.full_name}`} onClose={onClose} onSubmit={submit}
      footer={<SubmitButton busy={busy}>{isNew ? 'Add user' : 'Save changes'}</SubmitButton>}>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {errors.detail && <p role="alert" className="field-error col-span-full">{errors.detail}</p>}
        {field('first_name', 'First name', { required: true, autoFocus: true })}
        {field('middle_name', 'Middle name', {}, 'Optional. e.g. Santos or S.')}
        {field('last_name', 'Last name', { required: true })}
        {field('username', 'Username', { required: true, autoComplete: 'off' })}
        {field('position', 'Position')}
        {field('contact_no', 'Contact no.', { inputMode: 'tel' })}
        <Field as="select" id="u-role" label="Role" value={form.role} onChange={set('role')} disabled={isSelf}
          error={errors.role} hint={isSelf ? 'You can’t change your own role.' : 'Decides what this person can see and do.'}>
          {Object.entries(ROLE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </Field>
        {field('password', isNew ? 'Password' : 'New password', { type: 'password', autoComplete: 'new-password', required: isNew },
          isNew ? 'At least 8 characters. Give it to the user in person.' : 'Leave blank to keep the current password.')}
        {!isNew && (
          <div className="col-span-full">
            <label className="flex items-center gap-2 text-sm font-medium">
              <input type="checkbox" className="size-4 accent-brand" checked={form.is_active} onChange={set('is_active')}
                disabled={isSelf} aria-describedby="u-active-help" />
              Active account
            </label>
            <p id="u-active-help" className={errors.is_active ? 'field-error' : 'hint'}>
              {errors.is_active || (isSelf ? 'You can’t deactivate your own account.' : 'Inactive users can’t sign in. Their records stay.')}
            </p>
            {losesBoard && (
              <p ref={showIt} role="status" className="mt-2 text-sm font-medium">
                This also replaces the big screen link. Open the new link on the big screen afterwards (Job board, Big screen link).
              </p>
            )}
          </div>
        )}
      </div>
    </Dialog>
  )
}
