import { clearAccessToken } from '../services/api.js'

const USER_KEY = 'doontime.user'

export function readStoredUser() {
  try {
    const value = sessionStorage.getItem(USER_KEY)
    return value ? JSON.parse(value) : null
  } catch {
    sessionStorage.removeItem(USER_KEY)
    return null
  }
}

export function storeUser(user) {
  sessionStorage.setItem(USER_KEY, JSON.stringify(user))
}

export function clearStoredCredentials() {
  clearAccessToken()
  sessionStorage.removeItem(USER_KEY)
}
