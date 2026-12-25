import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AuthContext, isConfirmedLogout, logoutFailureMessage } from './auth-context'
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
  const [logoutError, setLogoutError] = useState('')
  const [logoutInProgress, setLogoutInProgress] = useState(false)
  const logoutInProgressRef = useRef(false)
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
    setLogoutError('')
    const response = await api.login(email, password)
    setAccessToken(response.access_token)
    storeUser(response.user)
    setUser(response.user)
    setSessionStatus('authenticated')
    return response.user
  }

  async function logout() {
    if (logoutInProgressRef.current) {
      return { confirmed: false, duplicate: true }
    }
    logoutInProgressRef.current = true
    setLogoutInProgress(true)
    setLogoutError('')
    validationId.current += 1
    try {
      const response = await api.logout()
      if (!isConfirmedLogout(response)) {
        throw new Error('The server did not confirm token revocation.')
      }
      clearStoredCredentials()
      setUser(null)
      setSessionError('')
      setSessionStatus('unauthenticated')
      return { confirmed: true }
    } catch (error) {
      setLogoutError(logoutFailureMessage(error))
      return { confirmed: false }
    } finally {
      logoutInProgressRef.current = false
      setLogoutInProgress(false)
    }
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
      logoutError,
      logoutInProgress,
      retrySessionValidation,
    }),
    [user, checkingSession, sessionStatus, sessionError, logoutError, logoutInProgress, retrySessionValidation],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

