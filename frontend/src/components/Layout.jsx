import { ClipboardList, LayoutDashboard, LogOut, UserCog, Users } from 'lucide-react'
import { NavLink, Outlet, useNavigate } from 'react-router'
import { ROLE_LABELS } from '../api'
import { useAuth } from '../auth'

const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/users', label: 'Users', icon: Users, roles: ['ADMIN'] },
]

const linkClass = ({ isActive }) =>
  `flex h-9 items-center gap-3 rounded-md px-3 text-sm font-medium transition-colors ${
    isActive ? 'bg-nav-hover text-white shadow-[inset_3px_0_0_#7CC4DD]' : 'text-nav-text hover:bg-nav-hover hover:text-white'
  }`

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const signOut = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="flex min-h-screen">
      <a href="#main" className="sr-only z-10 rounded-md bg-surface px-3 py-2 focus:not-sr-only focus:absolute focus:top-2 focus:left-2">
        Skip to content
      </a>
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col bg-nav text-nav-text">
        <div className="flex items-center gap-3 px-5 py-5">
          <span className="grid size-9 place-items-center rounded-md bg-brand text-white">
            <ClipboardList size={20} aria-hidden="true" />
          </span>
          <div className="leading-tight">
            <p className="font-semibold text-white">ICT Job Requests</p>
            <p className="text-xs text-nav-muted">ICT Office</p>
          </div>
        </div>

        <nav aria-label="Main" className="flex-1 space-y-1 px-3 py-2">
          {NAV.filter((item) => !item.roles || item.roles.includes(user.role)).map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={linkClass}>
              <Icon size={18} aria-hidden="true" />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="space-y-1 border-t border-white/10 px-3 py-4">
          <div className="px-3 pb-2">
            <p className="truncate text-sm font-semibold text-white">{user.full_name || user.username}</p>
            <p className="text-xs text-nav-muted">{ROLE_LABELS[user.role]}</p>
          </div>
          <NavLink to="/account" className={linkClass}>
            <UserCog size={18} aria-hidden="true" />
            My account
          </NavLink>
          <button type="button" onClick={signOut} className={`${linkClass({ isActive: false })} w-full cursor-pointer`}>
            <LogOut size={18} aria-hidden="true" />
            Sign out
          </button>
        </div>
      </aside>

      <main id="main" className="min-w-0 flex-1">
        <Outlet />
      </main>
    </div>
  )
}
