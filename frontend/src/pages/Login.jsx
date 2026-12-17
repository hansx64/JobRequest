import { Check, Eye, EyeOff, FileText, Lock, Monitor, Printer, User, Wifi, Wrench } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router'
import api, { fieldErrors } from '../api'
import { useAuth } from '../auth'

// Sign in only: accounts are created and reset by the ICT admin, so there is no sign-up, SSO or email link.
export default function Login() {
  const { user } = useAuth()
  const [phase, setPhase] = useState('form') // form -> busy -> done -> welcome

  if (user && phase === 'form') return <Navigate to="/" replace />
  return (
    <AuthShell>
      {phase === 'welcome' ? <SuccessView user={user} /> : <AuthForm phase={phase} setPhase={setPhase} />}
    </AuthShell>
  )
}

// size px, position, rotation, delay (negative = start mid-loop), shown on small screens
const TILES = [
  { icon: FileText, size: 120, pos: 'top-[14%] left-[6%]', r: '-6deg', delay: '0s', small: true },
  { icon: Printer, size: 88, pos: 'bottom-[12%] left-[10%]', r: '5deg', delay: '-3s' },
  { icon: Monitor, size: 140, pos: 'top-[18%] right-[7%]', r: '4deg', delay: '-5s' },
  { icon: Wifi, size: 64, pos: 'bottom-[22%] right-[16%]', r: '-5deg', delay: '-1.5s', small: true },
  { icon: Wrench, size: 76, pos: 'top-[62%] left-[24%]', r: '7deg', delay: '-7s' },
]

function AuthShell({ children }) {
  return (
    <div className="auth-bg relative flex min-h-dvh flex-col overflow-hidden">
      {TILES.map(({ icon: Icon, size, pos, r, delay, small }) => (
        <span key={pos} aria-hidden="true" className={`auth-tile ${pos} ${small ? '' : 'max-[760px]:hidden'}`}
          style={{ width: size, height: size, '--r': r, animationDelay: delay }}>
          <Icon size={Math.round(size * 0.34)} strokeWidth={1.5} />
        </span>
      ))}
      <header className="relative flex items-center justify-between px-6 py-4">
        <div className="flex items-center gap-3">
          <span className="grid h-9 w-14 place-items-center rounded-md bg-white p-1 ring-1 ring-black/5">
            <img src="/ict-logo.png" alt="ICT" className="max-h-full" />
          </span>
          <span className="text-sm leading-tight">
            <span className="block font-semibold">Job Requests</span>
            <span className="block text-muted">ICT Unit, Mountain Province State University</span>
          </span>
        </div>
        <span className="text-sm text-muted max-[760px]:hidden">English</span>
      </header>
      <main className="relative flex flex-1 items-center justify-center px-4 py-8">
        <div className="w-full max-w-[420px] rounded-[22px] max-[760px]:max-w-none bg-surface p-7 shadow-[0_0_0_1px_rgb(14_58_30/0.06),0_30px_80px_-30px_rgb(14_58_30/0.35)]">
          {children}
        </div>
      </main>
    </div>
  )
}

function shake(el) {
  if (el && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    el.animate([0, -6, 6, -4, 4, 0].map((x) => ({ transform: `translateX(${x}px)` })), { duration: 380, easing: 'ease-in-out' })
  }
}

function AuthForm({ phase, setPhase }) {
  const { login, setUser } = useAuth()
  const navigate = useNavigate()
  const notice = useLocation().state?.notice // e.g. the login was moved to another device
  const [transfer, setTransfer] = useState(null) // this account is open elsewhere: waiting for that device's answer
  const [form, setForm] = useState({ username: '', password: '' })
  const [errors, setErrors] = useState({})
  const [serverError, setServerError] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const refs = { username: useRef(null), password: useRef(null), card: useRef(null) }

  const submit = async (e) => {
    e.preventDefault()
    const found = {}
    if (!form.username.trim()) found.username = 'Enter your username.'
    if (!form.password) found.password = 'Enter your password.'
    setErrors(found)
    setServerError('')
    const invalid = Object.keys(found)
    if (invalid.length) {
      invalid.forEach((k) => shake(refs[k].current?.parentElement))
      refs[invalid[0]].current?.focus()
      return
    }
    setPhase('busy')
    try {
      await login(form.username.trim(), form.password)
      signedIn()
    } catch (err) {
      if (err.response?.status === 409 && err.response.data.transfer) {
        setTransfer(err.response.data.transfer)
        return
      }
      fail(fieldErrors(err).detail || 'Couldn’t sign in. Try again.')
    }
  }
  const signedIn = () => {
    setPhase('done') // green button with a check, then the welcome view, then the app
    setTimeout(() => setPhase('welcome'), 450)
    setTimeout(() => navigate('/', { replace: true }), 450 + 1500)
  }
  const fail = (message) => {
    setTransfer(null)
    setPhase('form')
    setServerError(message)
    shake(refs.card.current)
  }

  useEffect(() => { // ask every 2 s whether the other device answered; the server gives up after 1 minute
    if (!transfer) return
    let current = true
    const poll = async () => {
      try {
        const r = await api.post('/auth/login/transfer/', { token: transfer })
        if (!current) { // cancelled while the answer was on its way: don't stay signed in
          if (r.status === 200) api.post('/auth/logout/').catch(() => {})
          return
        }
        if (r.status === 200) {
          setTransfer(null)
          setUser(r.data)
          signedIn()
        } else timer = setTimeout(poll, 2000)
      } catch (err) {
        if (current) fail(fieldErrors(err).detail || 'Couldn’t sign in. Try again.')
      }
    }
    let timer = setTimeout(poll, 2000)
    return () => { current = false; clearTimeout(timer) }
  }, [transfer])

  const set = (k) => (e) => {
    setForm({ ...form, [k]: e.target.value })
    if (errors[k]) setErrors({ ...errors, [k]: undefined })
  }
  const busy = phase !== 'form'

  if (transfer) return (
    <div role="status">
      <h1 className="text-2xl font-semibold">Already signed in</h1>
      <p className="mt-3 text-sm">
        This account is already signed in on another device. We asked that device to let you sign in here.
      </p>
      <p className="mt-2 text-sm text-muted">Waiting for an answer, up to 1 minute…</p>
      <button type="button" className="btn btn-secondary mt-6 w-full" onClick={() => {
        api.post('/auth/login/transfer/', { token: transfer, cancel: true }).catch(() => {})
        setTransfer(null)
        setPhase('form')
      }}>
        Cancel
      </button>
    </div>
  )

  return (
    <form ref={refs.card} onSubmit={submit} noValidate>
      <h1 className="text-2xl font-semibold">Sign in</h1>
      <p className="mt-1 text-sm text-muted">Use the account the ICT admin gave you.</p>

      {notice && !serverError && (
        <p role="status" className="mt-5 rounded-lg border border-line bg-zebra px-3 py-2 text-sm">{notice}</p>
      )}
      {serverError && (
        <p role="alert" className="mt-5 rounded-lg border border-danger/30 bg-danger-soft px-3 py-2 text-sm text-danger">{serverError}</p>
      )}

      <AuthField id="username" label="Username" icon={User} error={errors.username}>
        <input ref={refs.username} id="username" className="auth-input h-[46px] w-full rounded-lg border border-line-strong bg-surface pr-3 pl-10 text-sm"
          autoComplete="username" autoFocus value={form.username} onChange={set('username')} disabled={busy}
          aria-invalid={!!errors.username} aria-describedby={errors.username ? 'username-error' : undefined} />
      </AuthField>

      <AuthField id="password" label="Password" icon={Lock} error={errors.password}>
        <input ref={refs.password} id="password" type={showPassword ? 'text' : 'password'}
          className="auth-input h-[46px] w-full rounded-lg border border-line-strong bg-surface pr-11 pl-10 text-sm"
          autoComplete="current-password" value={form.password} onChange={set('password')} disabled={busy}
          aria-invalid={!!errors.password} aria-describedby={errors.password ? 'password-error' : undefined} />
        <button type="button" onClick={() => setShowPassword(!showPassword)}
          className="absolute inset-y-0 right-0 grid w-11 cursor-pointer place-items-center rounded-r-lg text-muted hover:text-ink"
          aria-label={showPassword ? 'Hide password' : 'Show password'} aria-pressed={showPassword}>
          {showPassword ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
        </button>
      </AuthField>

      <p className="mt-3 text-sm text-muted">Forgot your password? Ask the ICT admin to reset it.</p>

      <button type="submit" disabled={busy}
        className={`mt-6 inline-flex h-[46px] w-full items-center justify-center gap-2 rounded-lg text-sm font-semibold text-paper transition-colors
          ${phase === 'done' ? 'bg-success' : 'bg-brand hover:bg-brand-hover'} ${phase === 'busy' ? 'auth-sheen' : ''}`}>
        {phase === 'done' ? <><Check size={18} aria-hidden="true" /> Signed in</> : phase === 'busy' ? 'Signing in…' : 'Sign in'}
      </button>
    </form>
  )
}

function AuthField({ id, label, icon: Icon, error, children }) {
  return (
    <div className="mt-4">
      <label htmlFor={id} className="label">{label}</label>
      <div className="relative">
        <Icon size={18} aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3.5 -translate-y-1/2 text-muted" />
        {children}
      </div>
      {error && <p id={`${id}-error`} role="alert" className="field-error">{error}</p>}
    </div>
  )
}

function SuccessView({ user }) {
  const first = (user?.full_name || user?.username || '').split(' ')[0]
  return (
    <div className="py-6 text-center" role="status">
      <span className="mx-auto grid size-16 place-items-center rounded-full bg-success text-paper">
        <svg viewBox="0 0 24 24" className="auth-check size-8" fill="none" stroke="currentColor" strokeWidth="2.5"
          strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M5 12.5l4.5 4.5L19 7.5" pathLength="1" />
        </svg>
      </span>
      <h1 className="mt-5 text-2xl font-semibold">Welcome, {first}</h1>
      <p className="mt-1 text-sm text-muted">Opening your dashboard…</p>
      <div className="mx-auto mt-6 h-1 w-40 overflow-hidden rounded-full bg-line">
        <div className="auth-progress h-full bg-brand" />
      </div>
    </div>
  )
}
