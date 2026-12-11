import axios from 'axios'

// Django session + CSRF: axios copies the csrftoken cookie into X-CSRFToken on unsafe requests.
const api = axios.create({
  baseURL: '/api',
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
  withXSRFToken: true,
})

// Session expired mid-use: send the user back to sign in.
api.interceptors.response.use(undefined, (error) => {
  const notLoggedIn = error.response?.status === 403 && /credentials were not provided/.test(error.response.data?.detail)
  if (notLoggedIn && !error.config.url.startsWith('/auth/') && window.location.pathname !== '/login') {
    window.location.assign('/login')
  }
  return Promise.reject(error)
})

export const ROLE_LABELS = { ADMIN: 'Admin', FRONT_DESK: 'Front desk', IT_PERSONNEL: 'IT personnel' }

export const STATUS_LABELS = {
  FOR_ASSIGNMENT: 'For assignment',
  PENDING_APPROVAL: 'Pending approval', // old history only: the approval step was removed
  APPROVED: 'Approved', // old history only
  DISAPPROVED: 'Disapproved',
  ASSIGNED: 'Assigned',
  IN_PROGRESS: 'In progress',
  COMPLETED: 'Completed',
  FOR_RECOMMENDATION: 'For recommendation',
  CLOSED_UNRESOLVED: 'Closed – unresolved',
  CANCELLED: 'Cancelled',
}

export const GENDER_LABELS = { F: 'F', M: 'M', LGBTQ: 'LGBTQ' }


export const formatDateTime = (iso) =>
  iso ? new Date(iso).toLocaleString('en-PH', { dateStyle: 'medium', timeStyle: 'short' }) : '—'
export const formatDate = (iso) => (iso ? new Date(iso).toLocaleDateString('en-PH', { dateStyle: 'medium' }) : '—')

/** Field errors from a DRF 400 response, as { field: 'message' }. */
export function fieldErrors(error) {
  const data = error.response?.data
  if (!data || typeof data !== 'object') return { detail: 'Could not reach the server. Check the connection and try again.' }
  return Object.fromEntries(Object.entries(data).map(([k, v]) => [k, Array.isArray(v) ? v.join(' ') : String(v)]))
}

export default api

/** Hours as "5.5 h", or days past two days ("3.2 d"). */
/** A report cell by its column kind (see apps/reports/export.py). */
export const formatCell = (kind, v) =>
  v == null || v === '' ? (kind === 'text' || kind === 'long' ? '' : '—')
    : kind === 'hours' ? v.toFixed(1) : kind === 'datetime' ? formatDateTime(v) : v
export const formatHours = (h) => (h == null ? '—' : h >= 48 ? `${(h / 24).toFixed(1)} d` : `${h.toFixed(1)} h`)

/** "2 days ago"-style age of a timestamp. */
export function since(iso) {
  const mins = Math.round((Date.now() - new Date(iso)) / 60000)
  if (mins < 60) return `${Math.max(mins, 0)} min`
  if (mins < 48 * 60) return `${Math.round(mins / 60)} h`
  return `${Math.round(mins / 1440)} days`
}
