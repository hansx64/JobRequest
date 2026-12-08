import { createContext, useContext, useEffect, useState } from 'react'
import api from './api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(undefined) // undefined = still checking the session

  useEffect(() => {
    api.get('/auth/csrf/')
      .then(() => api.get('/auth/me/'))
      .then((r) => setUser(r.data))
      .catch(() => setUser(null))
  }, [])

  const login = async (username, password) => setUser((await api.post('/auth/login/', { username, password })).data)
  const logout = async () => {
    await api.post('/auth/logout/')
    setUser(null)
  }

  return <AuthContext.Provider value={{ user, setUser, login, logout }}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
