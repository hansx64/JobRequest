import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { AuthProvider, useAuth } from './auth'
import Layout from './components/Layout'
import Account from './pages/Account'
import AccomplishmentReport from './pages/AccomplishmentReport'
import ActivityLog from './pages/ActivityLog'
import Board from './pages/Board'
import Categories from './pages/Categories'
import Dashboard from './pages/Dashboard'
import Departments from './pages/Departments'
import JobOrderPrint from './pages/JobOrderPrint'
import ReportPrint from './pages/ReportPrint'
import Login from './pages/Login'
import Reports from './pages/Reports'
import RequestDetail from './pages/RequestDetail'
import RequestForm from './pages/RequestForm'
import Requests from './pages/Requests'
import Settings from './pages/Settings'
import Users from './pages/Users'

// Guards only hide screens; the API enforces every permission.
function RequireAuth({ roles, children }) {
  const { user } = useAuth()
  if (user === undefined) return <p className="p-8 text-sm text-muted" role="status">Loading…</p>
  if (!user) return <Navigate to="/login" replace />
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />
  return children
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/requests/:id/print" element={<RequireAuth roles={['FRONT_DESK']}><JobOrderPrint /></RequireAuth>} />
          <Route path="/board" element={<Board />} /> {/* staff login or the private board link (?key=); checked in Board */}
          <Route path="/reports/print" element={<RequireAuth roles={['ADMIN', 'FRONT_DESK']}><ReportPrint /></RequireAuth>} />
          <Route element={<RequireAuth><Layout /></RequireAuth>}>
            <Route index element={<Dashboard />} />
            <Route path="requests" element={<Requests />} />
            <Route path="requests/new" element={<RequireAuth roles={['FRONT_DESK']}><RequestForm key="new" /></RequireAuth>} />
            <Route path="requests/past" element={<RequireAuth roles={['FRONT_DESK']}><RequestForm key="past" past /></RequireAuth>} />
            <Route path="requests/:id" element={<RequestDetail />} />
            <Route path="requests/:id/edit" element={<RequireAuth roles={['ADMIN', 'FRONT_DESK']}><RequestForm /></RequireAuth>} />
            <Route path="reports" element={<RequireAuth roles={['ADMIN', 'FRONT_DESK']}><Reports /></RequireAuth>} />
            <Route path="my-report" element={<RequireAuth roles={['IT_PERSONNEL']}><AccomplishmentReport /></RequireAuth>} />
            <Route path="activity" element={<RequireAuth roles={['ADMIN']}><ActivityLog /></RequireAuth>} />
            <Route path="users" element={<RequireAuth roles={['ADMIN']}><Users /></RequireAuth>} />
            <Route path="offices" element={<RequireAuth roles={['ADMIN']}><Departments /></RequireAuth>} />
            <Route path="categories" element={<RequireAuth roles={['ADMIN']}><Categories /></RequireAuth>} />
            <Route path="settings" element={<RequireAuth roles={['ADMIN']}><Settings /></RequireAuth>} />
            <Route path="account" element={<Account />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
