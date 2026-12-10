import { ChevronDown } from 'lucide-react'
import { useEffect, useState } from 'react'

/**
 * Type-to-search dropdown (WAI-ARIA combobox): typing searches the options like a search bar
 * (every typed word, in any order, anywhere in the name or code),
 * the chevron opens the full list. `value` is the chosen option's id; onChange gets the new id ('' when cleared).
 */
export default function Combobox({ id, label, options, value, onChange, error, required, placeholder }) {
  const chosen = options.find((o) => String(o.id) === String(value))
  const [text, setText] = useState(chosen?.name ?? '')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  useEffect(() => setText(chosen?.name ?? ''), [chosen?.name])
  useEffect(() => { if (open) document.getElementById(`${id}-list-${shown[active]?.id}`)?.scrollIntoView({ block: 'nearest' }) })

  const q = text.trim().toLowerCase()
  const typing = open && q && q !== chosen?.name.toLowerCase()
  const words = q.split(/\s+/)
  const shown = typing ? options.filter((o) => words.every((w) => `${o.name} ${o.code ?? ''}`.toLowerCase().includes(w))) : options

  const pick = (o) => { onChange(o ? o.id : ''); setText(o?.name ?? ''); setOpen(false) }
  const show = () => { setActive(Math.max(0, shown.indexOf(chosen))); setOpen(true) }
  // Leaving the field keeps an exact name match, clears an empty box, and otherwise restores the last choice.
  const leave = () => {
    if (!open) return
    pick(!q ? null : options.find((o) => o.name.toLowerCase() === q) ?? chosen)
  }

  const onKeyDown = (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      if (!open) return show()
      const step = e.key === 'ArrowDown' ? 1 : -1
      setActive((a) => (a + step + shown.length) % Math.max(shown.length, 1))
    } else if (e.key === 'Enter' && open) {
      e.preventDefault() // choose, don't submit the form
      if (shown[active]) pick(shown[active])
    } else if (e.key === 'Escape' && open) {
      e.preventDefault()
      setText(chosen?.name ?? '')
      setOpen(false)
    }
  }

  const listId = `${id}-list`
  return (
    <div className="relative" onBlur={(e) => !e.currentTarget.contains(e.relatedTarget) && leave()}>
      <label htmlFor={id} className="label">
        {label}
        {required && <span className="text-danger" aria-hidden="true"> *</span>}
      </label>
      <div className="relative">
      <input id={id} type="text" role="combobox" autoComplete="off" className="input pr-10" placeholder={placeholder}
        aria-expanded={open} aria-controls={listId} aria-autocomplete="list" aria-required={required}
        aria-activedescendant={open && shown[active] ? `${listId}-${shown[active].id}` : undefined}
        aria-invalid={!!error} aria-describedby={error ? `${id}-error` : undefined}
        value={text} onKeyDown={onKeyDown} onClick={() => !open && show()}
        onChange={(e) => { setText(e.target.value); setActive(0); setOpen(true) }} />
      <button type="button" tabIndex={-1} aria-label={`Show all ${label} options`}
        onMouseDown={(e) => e.preventDefault()} // keep focus in the input
        onClick={() => { document.getElementById(id).focus(); open ? setOpen(false) : show() }}
        className="absolute inset-y-0 right-1 my-auto grid size-9 place-items-center rounded-md text-muted hover:text-ink">
        <ChevronDown aria-hidden="true" className={`size-4 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>
      </div>
      {open && (
        <ul id={listId} role="listbox" aria-label={label}
          className="absolute z-20 mt-1 max-h-64 w-full overflow-auto rounded-lg border border-line-strong bg-surface py-1 shadow-lg">
          {shown.length === 0 && <li className="px-3 py-2 text-sm text-muted">No match for “{text.trim()}”</li>}
          {shown.map((o, i) => (
            <li key={o.id} id={`${listId}-${o.id}`} role="option" aria-selected={o === chosen}
              onMouseDown={(e) => e.preventDefault()} onClick={() => pick(o)} onMouseEnter={() => setActive(i)}
              className={`flex cursor-pointer items-baseline justify-between gap-3 px-3 py-2 ${i === active ? 'bg-brand/10' : ''} ${o === chosen ? 'font-semibold' : ''}`}>
              <span>{o.name}</span>
              {o.code && <span className="text-sm text-muted">{o.code}</span>}
            </li>
          ))}
        </ul>
      )}
      {error && <p id={`${id}-error`} className="field-error">{error}</p>}
    </div>
  )
}
