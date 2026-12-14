import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, tokens } from './api'

const Ctx = createContext(null)
export const useAuth = () => useContext(Ctx)

export function AuthProvider({ children }) {
  const [me, setMe] = useState(null)
  const [loading, setLoading] = useState(!!tokens.get().access)

  const reload = useCallback(async (throwOnFail = false) => {
   try { setMe((await api.get('/api/auth/me/')).data) }
   catch (e) { setMe(null); tokens.clear(); if (throwOnFail) throw e }
   finally { setLoading(false) }
  }, [])
  useEffect(() => { if (tokens.get().access) reload() }, [reload])

  const login = async (email, password) => {
  const r = await api.post('/api/auth/login/', { email, password })
  tokens.set(r.data.access, r.data.refresh)
  await reload(true)
  }
  const register = async (payload) => {
  const r = await api.post('/api/auth/register/', payload)
  tokens.set(r.data.access, r.data.refresh)
  await reload(true)
  }
  const logout = () => { tokens.clear(); setMe(null) }
  const can = (...codes) => !!me && codes.some((c) => me.permissions.includes(c))

  return <Ctx.Provider value={{ me, loading, login, register, logout, can, reload }}>{children}</Ctx.Provider>
}
