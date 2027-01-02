import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { ApiError, api, jsonBody } from './api'

export interface SessionUser {
  id: string
  role: 'admin' | 'student'
  login_id: string
  name: string
}

interface AuthContextValue {
  user: SessionUser | null
  loading: boolean
  error: string | null
  login: (loginId: string, secret: string, role: SessionUser['role']) => Promise<void>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      setUser(await api<SessionUser>('/api/auth/me'))
      setError(null)
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 401) {
        setUser(null)
        setError(null)
      } else {
        setError(caught instanceof Error ? caught.message : 'Unable to load your session.')
      }
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const login = useCallback(
    async (loginId: string, secret: string, role: SessionUser['role']) => {
      const signedIn = await api<SessionUser>('/api/auth/login', {
        method: 'POST',
        body: jsonBody({ login_id: loginId, secret, role }),
      })
      setUser(signedIn)
      setError(null)
    },
    [],
  )

  const logout = useCallback(async () => {
    await api('/api/auth/logout', { method: 'POST' })
    setUser(null)
  }, [])

  const value = useMemo(
    () => ({ user, loading, error, login, logout }),
    [user, loading, error, login, logout],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider.')
  return context
}
