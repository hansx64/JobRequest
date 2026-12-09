import { BarChart3, Building2, FileText, History, LayoutDashboard, LogOut, Moon, Settings, Sun, Tags, UserCog, Users } from 'lucide-react'
import { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router'
import { ROLE_LABELS } from '../api'
import { useAuth } from '../auth'

const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/requests', label: 'Job requests', techLabel: 'My jobs', icon: FileText },
  { to: '/reports', label: 'Reports', icon: BarChart3, roles: ['ADMIN'] },
  { to: '/activity', label: 'Activity log', icon: History, roles: ['ADMIN'] },
  { to: '/users', label: 'Users', icon: Users, roles: ['ADMIN'], group: 'Setup' },
  { to: '/departments', label: 'Departments', icon: Building2, roles: ['ADMIN'], group: 'Setup' },
  { to: '/categories', label: 'Categories', icon: Tags, roles: ['ADMIN'], group: 'Setup' },
  { to: '/settings', label: 'Settings', icon: Settings, roles: ['ADMIN'], group: 'Setup' },
]

// macOS source list: the selected item is an accent pill; other icons wear the accent tint.
const linkClass = ({ isActive }) =>
  `flex h-8 items-center gap-2.5 rounded-[7px] px-2.5 text-sm transition-colors ${
    isActive ? 'bg-brand font-medium text-paper [&_svg]:text-paper' : 'text-nav-text hover:bg-ink/5 [&_svg]:text-brand'
  }`

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [dark, setDark] = useState(() => document.documentElement.dataset.theme === 'dark')

  const toggleTheme = () => {
    const theme = dark ? 'light' : 'dark'
    document.documentElement.dataset.theme = theme
    localStorage.setItem('theme', theme)
    setDark(!dark)
  }

  const signOut = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="flex min-h-screen gap-2 p-2 print:block print:p-0">
      <a href="#main" className="sr-only z-10 rounded-md bg-surface px-3 py-2 focus:not-sr-only focus:absolute focus:top-2 focus:left-2">
        Skip to content
      </a>
      <aside className="sticky top-2 flex h-[calc(100vh-1rem)] w-60 shrink-0 flex-col rounded-xl border border-ink/[0.08]
        bg-nav/80 text-nav-text shadow-[0_8px_24px_-12px_rgb(0_0_0/0.18)] backdrop-blur-xl print:hidden">
        <div className="flex items-center gap-3 px-4 pt-4 pb-3">
          <span className="grid h-10 w-14 shrink-0 place-items-center rounded-lg bg-white p-1 ring-1 ring-black/5">
            <img src="/ict-logo.png" alt="ICT" className="max-h-full" />
          </span>
          <div className="leading-tight">
            <p className="font-semibold">Job Requests</p>
            <p className="text-xs text-nav-muted">ICT Unit, MPSU</p>
          </div>
        </div>

        <nav aria-label="Main" className="flex-1 space-y-0.5 px-2.5 py-2">
          {NAV.filter((item) => !item.roles || item.roles.includes(user.role)).map((item, i, items) => (
            <div key={item.to}>
              {item.group && item.group !== items[i - 1]?.group && (
                <p className="px-2.5 pt-4 pb-1 text-[11px] font-semibold text-nav-muted">{item.group}</p>
              )}
              <NavLink to={item.to} end={item.end} className={linkClass}>
                <item.icon size={18} aria-hidden="true" />
                {user.role === 'IT_PERSONNEL' && item.techLabel ? item.techLabel : item.label}
              </NavLink>
            </div>
          ))}
        </nav>

        <div className="space-y-0.5 border-t border-ink/[0.08] px-2.5 py-3">
          <div className="px-2.5 pb-2">
            <p className="truncate text-sm font-semibold">{user.full_name || user.username}</p>
            <p className="text-xs text-nav-muted">{ROLE_LABELS[user.role]}</p>
          </div>
          <NavLink to="/account" className={linkClass}>
            <UserCog size={18} aria-hidden="true" />
            My account
          </NavLink>
          <button type="button" onClick={toggleTheme} aria-pressed={dark} className={`${linkClass({ isActive: false })} w-full cursor-pointer`}>
            {dark ? <Moon size={18} aria-hidden="true" /> : <Sun size={18} aria-hidden="true" />}
            Dark mode
            <span className="ml-auto text-xs text-nav-muted" aria-hidden="true">{dark ? 'On' : 'Off'}</span>
          </button>
          <button type="button" onClick={signOut} className={`${linkClass({ isActive: false })} w-full cursor-pointer`}>
            <LogOut size={18} aria-hidden="true" />
            Sign out
          </button>
        </div>
      </aside>

      <main id="main" className="min-w-0 flex-1">
        <img src="/mpsu-header.jpg" alt="Mountain Province State University, Bontoc, Mountain Province"
          width="1655" height="192" className="block h-auto w-full rounded-xl print:hidden" />
        <Outlet />
      </main>
    </div>
  )
}
