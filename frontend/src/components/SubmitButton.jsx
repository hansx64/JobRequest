import { LoaderCircle } from 'lucide-react'

export default function SubmitButton({ busy, children, className = 'btn-primary', ...props }) {
  return (
    <button type="submit" className={`btn ${className}`} disabled={busy} {...props}>
      {busy && <LoaderCircle size={16} className="animate-spin" aria-hidden="true" />}
      {children}
    </button>
  )
}
