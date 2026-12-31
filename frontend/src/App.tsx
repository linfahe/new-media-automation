import { useCallback, useEffect, useState } from 'react'
import { App as AntApp } from 'antd'
import { api } from './api/client'
import { DashboardPage } from './pages/DashboardPage'
import { LoginPage } from './pages/LoginPage'
import type { User } from './types'

function Application() {
  const [user, setUser] = useState<User | null>(null)
  const [checking, setChecking] = useState(true)

  const logout = useCallback(async () => {
    try {
      await api.logout()
    } catch {
      // A stale token can be cleared locally.
    }
    window.localStorage.removeItem(api.tokenKey)
    setUser(null)
  }, [])

  useEffect(() => {
    if (!window.localStorage.getItem(api.tokenKey)) {
      setChecking(false)
      return
    }
    api
      .me()
      .then(setUser)
      .catch(() => window.localStorage.removeItem(api.tokenKey))
      .finally(() => setChecking(false))
  }, [])

  if (checking) return <div className="loading-page">正在加载...</div>
  if (!user) return <LoginPage onLoggedIn={setUser} />
  return <DashboardPage user={user} onLogout={logout} />
}

export default function App() {
  return (
    <AntApp>
      <Application />
    </AntApp>
  )
}
