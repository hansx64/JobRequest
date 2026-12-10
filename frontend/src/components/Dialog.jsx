import { X } from 'lucide-react'
import { useEffect, useId, useRef } from 'react'

/** Native modal dialog: focus trap, Esc to close and focus return come from the browser. */
export default function Dialog({ title, onClose, onSubmit, children, footer, wide, closeLabel = 'Cancel' }) {
  const ref = useRef(null)
  const titleId = useId()
  useEffect(() => ref.current.showModal(), [])

  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby={titleId}
      className={`m-auto w-full ${wide === 'xl' ? 'max-w-6xl' : wide ? 'max-w-2xl' : 'max-w-xl'} rounded-xl bg-surface p-0 text-ink shadow-2xl ring-1 ring-ink/10 backdrop:bg-black/25 backdrop:backdrop-blur-[2px]`}>
      <form onSubmit={(e) => { e.preventDefault(); onSubmit() }} noValidate>
        <div className="flex items-center justify-between border-b border-line px-6 py-3.5">
          <h2 id={titleId} className="text-lg font-semibold">{title}</h2>
          <button type="button" onClick={onClose} className="btn btn-ghost size-8 px-0 text-muted" aria-label="Close">
            <X size={18} aria-hidden="true" />
          </button>
        </div>
        <div className="max-h-[70vh] overflow-y-auto px-6 py-5">{children}</div>
        <div className="flex justify-end gap-2 border-t border-line bg-zebra px-6 py-3">
          <button type="button" className="btn btn-secondary" onClick={onClose}>{closeLabel}</button>
          {footer}
        </div>
      </form>
    </dialog>
  )
}
