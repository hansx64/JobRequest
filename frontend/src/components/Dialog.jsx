import { X } from 'lucide-react'
import { useEffect, useId, useRef } from 'react'

/** Native modal dialog: focus trap, Esc to close and focus return come from the browser. */
export default function Dialog({ title, onClose, onSubmit, children, footer, wide, closeLabel = 'Cancel' }) {
  const ref = useRef(null)
  const titleId = useId()
  useEffect(() => ref.current.showModal(), [])

  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby={titleId}
      className={`m-auto w-[calc(100%-1rem)] ${wide === 'xl' ? 'max-w-6xl' : wide ? 'max-w-2xl' : 'max-w-xl'} rounded-xl bg-surface p-0 text-ink shadow-2xl ring-1 ring-ink/10 backdrop:bg-black/25 backdrop:backdrop-blur-[2px]`}>
      <form onSubmit={(e) => { e.preventDefault(); onSubmit() }} noValidate>
        <div className="flex items-center justify-between border-b border-line px-4 py-3.5 sm:px-6">
          <h2 id={titleId} className="text-lg font-semibold">{title}</h2>
          <button type="button" onClick={onClose} className="btn btn-ghost size-8 shrink-0 px-0 max-sm:-my-1.5 max-sm:-mr-2 max-sm:size-11 text-muted" aria-label="Close">
            <X size={18} aria-hidden="true" />
          </button>
        </div>
        <div className="max-h-[70vh] overflow-y-auto px-4 py-5 supports-[height:1dvh]:max-h-[min(70dvh,100dvh-10.5rem)] sm:px-6">{children}</div>
        <div className="flex flex-wrap justify-end gap-2 border-t border-line bg-zebra px-4 py-3 sm:px-6">
          <button type="button" className="btn btn-secondary" onClick={onClose}>{closeLabel}</button>
          {footer}
        </div>
      </form>
    </dialog>
  )
}
