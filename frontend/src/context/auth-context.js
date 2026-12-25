import { createContext } from 'react'

export const AuthContext = createContext(null)

export function isConfirmedLogout(response) {
  return response?.revoked === true
}

export function logoutFailureMessage(error) {
  if (error?.status === 0 || error?.code === 'network_error' || error?.code === 'timeout') {
    return 'Server logout could not be confirmed because the backend is unavailable. This browser session remains active, and the server-side token may still be valid until it expires.'
  }
  return 'Server logout could not be confirmed. This browser session remains active, and the server-side token may still be valid until it expires.'
}
