import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import api from '../api'
import { useAuth } from '../auth'
import { useLiveTick } from '../live'
import Dialog from './Dialog'

/** One device per account: when someone signs in elsewhere, this device is asked whether to hand the login over. */
export default function TransferPrompt() {
  const { setUser } = useAuth()
  const navigate = useNavigate()
  const tick = useLiveTick() // the sign-in attempt is logged, so the live stream announces it
  const [pending, setPending] = useState(null)

  useEffect(() => {
    api.get('/auth/transfer/').then((r) => setPending(r.data.request)).catch(() => {})
  }, [tick])
  useEffect(() => {
    if (!pending) return
    const timer = setTimeout(() => setPending(null), pending.seconds_left * 1000) // unanswered: the other device is refused
    return () => clearTimeout(timer)
  }, [pending])

  const answer = async (approve) => {
    setPending(null)
    try {
      await api.post('/auth/transfer/', { approve, id: pending.id })
    } catch {
      return // the request already ended; this device keeps its login
    }
    if (approve) {
      setUser(null)
      navigate('/login', { replace: true, state: { notice: 'You were signed out: your account is now signed in on the other device.' } })
    }
  }

  if (!pending) return null
  return (
    <Dialog title="Someone is signing in to your account" onClose={() => answer(false)} onSubmit={() => answer(true)}
      closeLabel="Stay signed in here" footer={<button type="submit" className="btn btn-primary">Sign in there instead</button>}>
      <p>A device at <strong>{pending.ip || 'an unknown address'}</strong> is trying to sign in with your account.</p>
      <p className="mt-2 text-sm text-muted">
        Allow it only if it is you. You'll be signed out here. If you don't answer within
        {' '}{pending.seconds_left} seconds, the other device is refused.
      </p>
    </Dialog>
  )
}
