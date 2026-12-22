import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AuthContext } from './auth-context'
import { api, getAccessToken, setAccessToken } from '../services/api'
import {
  clearStoredCredentials,
  readStoredUser,
  storeUser,
} from './auth-storage.js'

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => getAccessToken() ? readStoredUser() : null)
  const [sessionStatus, setSessionStatus] = useState(
    () => getAccessToken() ? 'checking' : 'unauthenticated',
  )
  const [sessionError, setSessionError] = useState('')
  const validationId = useRef(0)

  const validateSession = useCallback(async () => {
    const token = getAccessToken()
    if (!token) return

    const currentValidationId = ++validationId.current
    try {
      const response = await api.currentUser()
      if (
        currentValidationId !== validationId.current ||
        getAccessToken() !== token
      ) return
      if (!response?.user) {
        throw new Error('The API returned an invalid session response.')
      }
      setUser(response.user)
      storeUser(response.user)
      setSessionStatus('authenticated')
    } catch (error) {
      if (currentValidationId !== validationId.current) return
      if (error.status === 401) {
        clearStoredCredentials()
        setUser(null)
        setSessionError('')
        setSessionStatus('unauthenticated')
        return
      }
      if (getAccessToken() !== token) return
      setSessionError(error.message || 'Session validation is temporarily unavailable.')
      setSessionStatus('unavailable')
    }
  }, [])

  const retrySessionValidation = useCallback(() => {
    setSessionError('')
    setSessionStatus('checking')
    return validateSession()
  }, [validateSession])

  useEffect(() => {
    let active = true
    Promise.resolve().then(() => {
      if (active) validateSession()
    })
    return () => {
      active = false
      validationId.current += 1
    }
  }, [validateSession])

  useEffect(() => {
    const onUnauthorized = () => {
      validationId.current += 1
      clearStoredCredentials()
      setUser(null)
      setSessionError('')
      setSessionStatus('unauthenticated')
    }
    window.addEventListener('doontime:unauthorized', onUnauthorized)
    return () => window.removeEventListener('doontime:unauthorized', onUnauthorized)
  }, [])

  async function login(email, password) {
    validationId.current += 1
    setSessionError('')
    const response = await api.login(email, password)
    setAccessToken(response.access_token)
    storeUser(response.user)
    setUser(response.user)
    setSessionStatus('authenticated')
    return response.user
  }

  function logout() {
    validationId.current += 1
    clearStoredCredentials()
    setUser(null)
    setSessionError('')
    setSessionStatus('unauthenticated')
  }

  const checkingSession = sessionStatus === 'checking'
  const value = useMemo(
    () => ({
      user,
      login,
      logout,
      checkingSession,
      sessionStatus,
      sessionError,
      retrySessionValidation,
    }),
    [user, checkingSession, sessionStatus, sessionError, retrySessionValidation],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

