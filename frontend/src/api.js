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
  PENDING_APPROVAL: 'Pending approval',
  APPROVED: 'Approved',
  DISAPPROVED: 'Disapproved',
  ASSIGNED: 'Assigned',
  IN_PROGRESS: 'In progress',
  COMPLETED: 'Completed',
  FOR_RECOMMENDATION: 'For recommendation',
  CLOSED_UNRESOLVED: 'Closed – unresolved',
  CANCELLED: 'Cancelled',
}

export const PRIORITY_LABELS = { LOW: 'Low', NORMAL: 'Normal', HIGH: 'High', URGENT: 'Urgent' }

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
