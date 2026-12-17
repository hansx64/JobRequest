import { BarChart3, Building2, FileText, History, LayoutDashboard, Menu, Monitor, Settings, Tags, Users, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router'
import api from '../api'
import { connectLive, useLiveTick } from '../live'
import { useAuth } from '../auth'
import AccountMenu from './AccountMenu'
import TransferPrompt from './TransferPrompt'
import UnreadBadge from './UnreadBadge'

const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/requests', label: 'Job requests', techLabel: 'My jobs', icon: FileText, badge: 'requests' },
  { to: '/reports', label: 'Reports', icon: BarChart3, roles: ['ADMIN', 'FRONT_DESK'] },
  { to: '/my-report', label: 'Reports', icon: BarChart3, roles: ['IT_PERSONNEL'] }, // accomplishment report
  { to: '/board', label: 'Job board', icon: Monitor, roles: ['ADMIN', 'FRONT_DESK'] }, // wall display, no sidebar
  { to: '/activity', label: 'Activity log', icon: History, roles: ['ADMIN'] },
  { to: '/users', label: 'Users', icon: Users, roles: ['ADMIN'], group: 'Setup' },
  { to: '/offices', label: 'Offices', icon: Building2, roles: ['ADMIN'], group: 'Setup' },
  { to: '/categories', label: 'Categories', icon: Tags, roles: ['ADMIN'], group: 'Setup' },
  { to: '/settings', label: 'Settings', icon: Settings, roles: ['ADMIN'], group: 'Setup' },
]

// macOS source list: the selected item is an accent pill; other icons wear the accent tint.
const linkClass = ({ isActive }) =>
  `flex h-12 items-center gap-3.5 rounded-xl px-3.5 text-base transition-colors ${
    isActive ? 'bg-brand font-medium text-paper [&_svg]:text-paper' : 'text-nav-text hover:bg-ink/5 [&_svg]:text-brand'
  }`

export default function Layout() {
  const { user } = useAuth()
  const { pathname, key } = useLocation()
  const menu = useRef(null)
  useEffect(() => { menu.current.hidePopover?.() }, [key]) // phones: picking a page closes the menu

  // Unread badges: the count of new work, hidden once the item is opened until the count changes again.
  const seenKey = `navSeen:${user.id}`
  const [counts, setCounts] = useState({})
  const [seen, setSeen] = useState(() => JSON.parse(localStorage.getItem(seenKey) || '{}'))
  useEffect(connectLive, []) // one instant-update connection for the whole signed-in app
  const tick = useLiveTick()
  useEffect(() => {
    api.get('/nav-counts/').then((r) => setCounts(r.data)).catch(() => {})
  }, [pathname, tick])
  useEffect(() => {
    const open = NAV.find((item) => item.badge && pathname.startsWith(item.to))?.badge
    if (open && counts[open] !== undefined && seen[open] !== counts[open]) {
      const next = { ...seen, [open]: counts[open] }
      setSeen(next)
      localStorage.setItem(seenKey, JSON.stringify(next))
    }
  }, [pathname, counts, seen, seenKey])

  const badge = (key) => {
    const n = counts[key]
    const show = n > 0 && n !== seen[key]
    return <>
      {show && <span className="sr-only">, {n} new</span>}
      <UnreadBadge count={n} show={show} />
    </>
  }

  return (
    <div className="min-h-screen gap-2 p-2 lg:flex print:block print:p-0">
      <a href="#main" className="sr-only z-10 rounded-md bg-surface px-3 py-2 focus:not-sr-only focus:absolute focus:top-2 focus:left-2">
        Skip to content
      </a>
      <div className="sticky top-0 z-20 -mx-2 -mt-2 mb-2 flex items-center gap-2 border-b border-ink/[0.08] bg-nav px-2 py-1.5 text-nav-text lg:hidden print:hidden">
        <button type="button" popoverTarget="main-menu" className="flex h-11 cursor-pointer items-center gap-2 rounded-lg px-2.5 font-medium hover:bg-ink/5">
          <Menu size={22} className="text-brand" aria-hidden="true" /> Menu
          {badge('requests')}
        </button>
        <img src="/ict-logo.png" alt="ICT" className="ml-auto h-9 rounded-md bg-white p-1" />
      </div>
      {/* A column on desktop. Below 1024px it is a popover that slides in: the browser handles Esc, taps outside and focus. */}
      <aside ref={menu} id="main-menu" popover="auto" className="sticky inset-auto top-2 h-[calc(100vh-1rem)] w-72 shrink-0 flex-col overflow-visible rounded-xl border border-ink/[0.08]
        bg-nav/80 text-nav-text shadow-[0_8px_24px_-12px_rgb(0_0_0/0.18)] backdrop-blur-xl lg:flex print:hidden
        max-lg:fixed max-lg:top-0 max-lg:left-0 max-lg:h-dvh max-lg:-translate-x-full max-lg:rounded-l-none max-lg:bg-nav max-lg:backdrop:bg-black/40
        max-lg:transition-[translate,display,overlay] max-lg:duration-200 max-lg:transition-discrete max-lg:open:flex max-lg:open:translate-x-0 max-lg:starting:open:-translate-x-full">
        <div className="flex items-center gap-3 px-4 pt-4 pb-3">
          <span className="grid h-10 w-14 shrink-0 place-items-center rounded-lg bg-white p-1 ring-1 ring-black/5">
            <img src="/ict-logo.png" alt="ICT" className="max-h-full" />
          </span>
          <div className="leading-tight">
            <p className="font-semibold">Job Requests</p>
            <p className="text-xs text-nav-muted">ICT Unit, MPSU</p>
          </div>
          <button type="button" popoverTarget="main-menu" popoverTargetAction="hide" aria-label="Close menu"
            className="ml-auto grid size-11 cursor-pointer place-items-center rounded-lg text-nav-muted hover:bg-ink/5 lg:hidden">
            <X size={20} aria-hidden="true" />
          </button>
        </div>

        <nav aria-label="Main" className="min-h-0 flex-1 space-y-1 overflow-y-auto px-3 py-2">
          {NAV.filter((item) => !item.roles || item.roles.includes(user.role)).map((item, i, items) => (
            <div key={item.to}>
              {item.group && item.group !== items[i - 1]?.group && (
                <p className="px-3 pt-5 pb-1.5 text-xs font-semibold text-nav-muted">{item.group}</p>
              )}
              <NavLink to={item.to} end={item.end} className={linkClass}>
                <item.icon size={22} aria-hidden="true" />
                {user.role === 'IT_PERSONNEL' && item.techLabel ? item.techLabel : item.label}
                {item.badge && counts[item.badge] !== undefined && badge(item.badge)}
              </NavLink>
            </div>
          ))}
        </nav>

        <div className="border-t border-ink/[0.08] p-2.5">
          <AccountMenu />
        </div>
      </aside>

      <main id="main" className="min-w-0 flex-1">
        <img src="/mpsu-header.jpg" alt="Mountain Province State University, Bontoc, Mountain Province"
          width="1655" height="192" className="block h-auto w-full rounded-xl print:hidden" />
        <Outlet />
      </main>
      <TransferPrompt />
    </div>
  )
}
