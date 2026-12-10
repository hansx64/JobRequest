import { ChevronUp, LogOut, Moon, Sun, UserCog } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { ROLE_LABELS } from '../api'
import { useAuth } from '../auth'

const initials = (name) => name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase()

/**
 * Account card at the bottom of the sidebar. It opens a menu above itself with My account, the light/dark theme
 * and Sign out (ARIA menu: focus moves in on open, arrow keys move between items, Escape and outside clicks close
 * it and return focus to the card). Animation lives in index.css (.acct-menu).
 */
export default function AccountMenu() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [dark, setDark] = useState(() => document.documentElement.dataset.theme === 'dark')
  const wrap = useRef(null)
  const trigger = useRef(null)
  const menu = useRef(null)
  const id = useId()
  const name = user.full_name || user.username

  const items = () => [...menu.current.querySelectorAll('[role^="menuitem"]')]
  const close = (refocus = true) => {
    setOpen(false)
    if (refocus) trigger.current.focus()
  }

  useEffect(() => {
    if (!open) return
    items()[0].focus()
    const outside = (e) => !wrap.current.contains(e.target) && close(false)
    document.addEventListener('pointerdown', outside)
    return () => document.removeEventListener('pointerdown', outside)
  }, [open])

  const onKeyDown = (e) => {
    if (e.key === 'Escape') { e.preventDefault(); close() }
    const step = { ArrowDown: 1, ArrowUp: -1 }[e.key]
    if (!step) return
    e.preventDefault()
    const list = items()
    list[(list.indexOf(document.activeElement) + step + list.length) % list.length].focus()
  }

  const setTheme = (toDark) => {
    document.documentElement.dataset.theme = toDark ? 'dark' : 'light'
    localStorage.setItem('theme', toDark ? 'dark' : 'light')
    setDark(toDark)
  }
  const go = (fn) => () => { close(); fn() }
  const row = 'acct-row flex h-11 w-full cursor-pointer items-center gap-3 rounded-lg px-3 text-left text-sm font-medium outline-none'

  return (
    <div ref={wrap} className="relative">
      <div ref={menu} id={id} role="menu" aria-label="Account" data-open={open || undefined} onKeyDown={onKeyDown}
        className="acct-menu absolute bottom-full left-0 z-20 mb-2 w-full rounded-xl border border-ink/10 bg-surface p-1.5 text-ink shadow-[0_12px_32px_-8px_rgb(0_0_0/0.35)]">
        <div className="acct-row border-b border-line px-3 pt-1.5 pb-2.5" style={{ '--i': 0 }}>
          <p className="truncate text-sm font-semibold">{name}</p>
          <p className="text-xs text-muted">{ROLE_LABELS[user.role]}{user.position ? ` · ${user.position}` : ''}</p>
        </div>
        <button type="button" role="menuitem" tabIndex={-1} onClick={go(() => navigate('/account'))} style={{ '--i': 1 }}
          className={`${row} mt-1.5 hover:bg-zebra focus-visible:bg-zebra`}>
          <UserCog size={18} className="text-brand" aria-hidden="true" /> My account
        </button>
        <div className="acct-row flex h-11 items-center gap-3 px-3 text-sm font-medium" style={{ '--i': 2 }} role="group" aria-label="Theme">
          <span aria-hidden="true" className="flex-1">Theme</span>
          <div className="relative grid grid-cols-2 rounded-lg bg-paper p-0.5">
            <span aria-hidden="true" className="acct-thumb absolute inset-y-0.5 left-0.5 w-[calc(50%-2px)] rounded-md bg-surface shadow-sm ring-1 ring-ink/10"
              style={{ transform: `translateX(${dark ? '100%' : '0'})` }} />
            {[[false, 'Light', Sun], [true, 'Dark', Moon]].map(([value, label, Icon]) => (
              <button key={label} type="button" role="menuitemradio" aria-checked={dark === value} aria-label={`${label} theme`}
                tabIndex={-1} onClick={() => setTheme(value)}
                className={`relative grid h-8 w-10 cursor-pointer place-items-center rounded-md outline-none focus-visible:ring-2 focus-visible:ring-brand ${dark === value ? 'text-ink' : 'text-muted hover:text-ink'}`}>
                <Icon size={16} aria-hidden="true" />
              </button>
            ))}
          </div>
        </div>
        <button type="button" role="menuitem" tabIndex={-1} onClick={go(async () => { await logout(); navigate('/login', { replace: true }) })}
          style={{ '--i': 3 }} className={`${row} text-ink hover:bg-danger/10 hover:text-danger focus-visible:bg-danger/10 focus-visible:text-danger`}>
          <LogOut size={18} aria-hidden="true" /> Sign out
        </button>
      </div>

      <button ref={trigger} type="button" aria-haspopup="menu" aria-expanded={open} aria-controls={id}
        onClick={() => (open ? close() : setOpen(true))}
        className={`flex h-[50px] w-full cursor-pointer items-center gap-3 rounded-xl px-2.5 text-left transition-colors ${open ? 'bg-ink/[0.06]' : 'hover:bg-ink/5'}`}>
        <span aria-hidden="true" className="grid size-9 shrink-0 place-items-center rounded-full bg-brand text-sm font-semibold text-paper">
          {initials(name) || '?'}
        </span>
        <span className="min-w-0 flex-1 leading-tight">
          <span className="block truncate text-sm font-semibold">{name}</span>
          <span className="block truncate text-xs text-nav-muted">{ROLE_LABELS[user.role]}</span>
        </span>
        <ChevronUp size={18} aria-hidden="true" className={`shrink-0 text-nav-muted transition-transform duration-200 ${open ? 'rotate-180' : ''}`} />
      </button>
    </div>
  )
}
