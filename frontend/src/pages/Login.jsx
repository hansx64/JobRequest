import { Eye, EyeOff, LoaderCircle } from 'lucide-react'
import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router'
import { fieldErrors } from '../api'
import { useAuth } from '../auth'

// Faint ruled lines: a nod to the paper job order form this system replaces.
const ruled = {
  backgroundImage: 'repeating-linear-gradient(to bottom, transparent 0 31px, rgb(255 255 255 / 0.06) 31px 32px)',
}

export default function Login() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ username: '', password: '' })
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to="/" replace />

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await login(form.username, form.password)
      navigate('/', { replace: true })
    } catch (err) {
      const errors = fieldErrors(err)
      setError(errors.detail || 'Enter your username and password.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen flex-col">
      <img src="/mpsu-header.jpg" alt="Mountain Province State University, Bontoc, Mountain Province"
        width="1655" height="192" className="block h-auto w-full" />
      <div className="grid flex-1 grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <section className="relative flex flex-col bg-nav text-nav-text" style={ruled}>
          <div className="flex flex-1 flex-col justify-between p-12">
            <span className="grid h-16 w-24 place-items-center rounded-lg bg-white p-2">
              <img src="/ict-logo.png" alt="Information and Communications Technology Unit" className="max-h-full" />
            </span>
            <div className="max-w-md">
              <h2 className="text-4xl leading-tight font-semibold text-white">ICT Job Requests</h2>
              <p className="mt-4 text-base leading-relaxed text-nav-text">
                Encode requests, track approvals and assignments, and keep every job order on record.
              </p>
            </div>
            <p className="text-sm text-nav-muted">For use on the office network only.</p>
          </div>
        </section>

        <section className="flex items-center justify-center bg-surface p-12">
          <form onSubmit={submit} className="w-full max-w-sm" noValidate>
            <h1 className="text-2xl font-semibold">Sign in</h1>
            <p className="mt-1 text-sm text-muted">Use the account the ICT admin gave you.</p>

            {error && (
              <p role="alert" className="mt-6 rounded-md border border-danger/30 bg-danger-soft px-3 py-2 text-sm text-danger">
                {error}
              </p>
            )}

            <div className="mt-6">
              <label htmlFor="username" className="label">Username</label>
              <input id="username" className="input" autoComplete="username" autoFocus required
                value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
            </div>

            <div className="mt-4">
              <label htmlFor="password" className="label">Password</label>
              <div className="relative">
                <input id="password" className="input pr-10" type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password" required
                  value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
                <button type="button" onClick={() => setShowPassword(!showPassword)}
                  className="absolute inset-y-0 right-0 grid w-10 cursor-pointer place-items-center rounded-r-md text-muted hover:text-ink"
                  aria-label={showPassword ? 'Hide password' : 'Show password'} aria-pressed={showPassword}>
                  {showPassword ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
                </button>
              </div>
            </div>

            <button type="submit" className="btn btn-primary mt-6 w-full" disabled={busy || !form.username || !form.password}>
              {busy && <LoaderCircle size={16} className="animate-spin" aria-hidden="true" />}
              {busy ? 'Signing in…' : 'Sign in'}
            </button>
          </form>
        </section>
      </div>
    </div>
  )
}
