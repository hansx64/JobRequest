import { createContext, useContext, useEffect, useState } from 'react'
import api from './api'

const AuthContext = createContext(null)

/** Accomplishment report drafts are personal: the next person on this PC must not find them. */
const dropDrafts = (exceptUserId) => Object.keys(localStorage)
  .filter((k) => k.startsWith('accomplishment-report:') && !k.startsWith(`accomplishment-report:${exceptUserId}:`))
  .forEach((k) => localStorage.removeItem(k))

export function AuthProvider({ children }) {
  const [user, setUser] = useState(undefined) // undefined = still checking the session

  useEffect(() => {
    api.get('/auth/csrf/')
      .then(() => api.get('/auth/me/'))
      .then((r) => setUser(r.data))
      .catch(() => setUser(null))
  }, [])
  useEffect(() => { if (user) dropDrafts(user.id) }, [user])

  const login = async (username, password) => setUser((await api.post('/auth/login/', { username, password })).data)
  const logout = async () => {
    await api.post('/auth/logout/')
    dropDrafts()
    setUser(null)
  }

  return <AuthContext.Provider value={{ user, setUser, login, logout }}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
