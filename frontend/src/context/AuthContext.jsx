import { useEffect, useMemo, useState } from 'react'
import { AuthContext } from './auth-context'
import { api, clearAccessToken, getAccessToken, setAccessToken } from '../services/api'

const USER_KEY = 'doontime.user'

function readStoredUser() {
  try {
    const value = sessionStorage.getItem(USER_KEY)
    return value ? JSON.parse(value) : null
  } catch {
    sessionStorage.removeItem(USER_KEY)
    return null
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => getAccessToken() ? readStoredUser() : null)
  const [checkingSession, setCheckingSession] = useState(Boolean(getAccessToken()))
  const [sessionError, setSessionError] = useState('')

  useEffect(() => {
    let active = true
    const token = getAccessToken()
    if (!token) return undefined

    api.currentUser()
      .then((response) => {
        if (!active) return
        setUser(response.user)
        sessionStorage.setItem(USER_KEY, JSON.stringify(response.user))
      })
      .catch((error) => {
        if (!active) return
        if (error.status !== 401) setSessionError(error.message)
        clearAccessToken()
        sessionStorage.removeItem(USER_KEY)
        setUser(null)
      })
      .finally(() => {
        if (active) setCheckingSession(false)
      })

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    const onUnauthorized = () => {
      clearAccessToken()
      sessionStorage.removeItem(USER_KEY)
      setUser(null)
    }
    window.addEventListener('doontime:unauthorized', onUnauthorized)
    return () => window.removeEventListener('doontime:unauthorized', onUnauthorized)
  }, [])

  async function login(email, password) {
    setSessionError('')
    const response = await api.login(email, password)
    setAccessToken(response.access_token)
    sessionStorage.setItem(USER_KEY, JSON.stringify(response.user))
    setUser(response.user)
    return response.user
  }

  function logout() {
    clearAccessToken()
    sessionStorage.removeItem(USER_KEY)
    setUser(null)
    setSessionError('')
  }

  const value = useMemo(
    () => ({ user, login, logout, checkingSession, sessionError }),
    [user, checkingSession, sessionError],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

