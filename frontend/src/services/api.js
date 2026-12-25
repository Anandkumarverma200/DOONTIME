const API_BASE_URL = (import.meta.env?.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')
const TOKEN_KEY = 'doontime.accessToken'
const REQUEST_TIMEOUT_MS = 15_000

export class ApiError extends Error {
  constructor(message, status, code = 'request_failed') {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

export function getAccessToken() {
  return sessionStorage.getItem(TOKEN_KEY)
}

export function setAccessToken(token) {
  sessionStorage.setItem(TOKEN_KEY, token)
}

export function clearAccessToken() {
  sessionStorage.removeItem(TOKEN_KEY)
}

async function fetchWithTimeout(url, options) {
  const controller = new AbortController()
  let timedOut = false
  const timeoutId = setTimeout(() => {
    timedOut = true
    controller.abort()
  }, REQUEST_TIMEOUT_MS)

  try {
    return await fetch(url, { ...options, signal: controller.signal })
  } catch {
    if (timedOut) {
      throw new ApiError('The API request timed out. Try again.', 0, 'timeout')
    }
    throw new ApiError(
      'Cannot reach the DO0NTIME API. Check the backend connection and try again.',
      0,
      'network_error',
    )
  } finally {
    clearTimeout(timeoutId)
  }
}

function handleUnauthorized(path, status) {
  if (status === 401 && path !== '/auth/login' && path !== '/auth/logout') {
    clearAccessToken()
    window.dispatchEvent(new Event('doontime:unauthorized'))
  }
}

async function readJsonBody(response) {
  const contentType = response.headers.get('content-type') || ''
  return contentType.includes('application/json') ? response.json() : null
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {})
  if (options.body !== undefined) headers.set('Content-Type', 'application/json')
  const token = getAccessToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const response = await fetchWithTimeout(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  })
  if (!response.ok) {
    handleUnauthorized(path, response.status)
    const body = await readJsonBody(response)
    throw new ApiError(
      body?.error?.message || `The API request failed (${response.status}).`,
      response.status,
      body?.error?.code,
    )
  }
  return readJsonBody(response)
}

async function download(path, filename) {
  const token = getAccessToken()
  const headers = new Headers()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  try {
    const response = await fetchWithTimeout(`${API_BASE_URL}${path}`, { headers })
    if (!response.ok) {
      handleUnauthorized(path, response.status)
      const body = await readJsonBody(response)
      throw new ApiError(
        body?.error?.message || 'The report could not be downloaded.',
        response.status,
        body?.error?.code,
      )
    }
    const blob = await response.blob()
    const url = window.URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = filename
    document.body.appendChild(anchor)
    anchor.click()
    anchor.remove()
    window.URL.revokeObjectURL(url)
  } catch (error) {
    if (error instanceof ApiError) throw error
    throw new ApiError('Cannot reach the DO0NTIME API.', 0, 'network_error')
  }
}

export const api = {
  health: () => request('/health'),
  login: (email, password) =>
    request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  logout: () => request('/auth/logout', { method: 'POST' }),
  currentUser: () => request('/auth/me'),
  machines: () => request('/machines'),
  machine: (machineId) => request(`/machines/${encodeURIComponent(machineId)}`),
  createMachine: (machine) =>
    request('/machines', {
      method: 'POST',
      body: JSON.stringify(machine),
    }),
  readings: (machineId, limit = 100) =>
    request(
      `/machines/${encodeURIComponent(machineId)}/readings?limit=${encodeURIComponent(limit)}`,
    ),
  simulateReading: (machineId) =>
    request(`/machines/${encodeURIComponent(machineId)}/simulate`, {
      method: 'POST',
    }),
  predictions: (machineId = null, limit = 100) =>
    machineId
      ? request(`/machines/${encodeURIComponent(machineId)}/predictions?limit=${encodeURIComponent(limit)}`)
      : request(`/predictions?limit=${encodeURIComponent(limit)}`),
  anomalies: (machineId = null, limit = 100) =>
    machineId
      ? request(`/machines/${encodeURIComponent(machineId)}/anomalies?limit=${encodeURIComponent(limit)}`)
      : request(`/anomalies?limit=${encodeURIComponent(limit)}`),
  workOrders: (machineId = null) =>
    machineId
      ? request(`/machines/${encodeURIComponent(machineId)}/work-orders`)
      : request('/work-orders'),
  updateWorkOrder: (workOrderId, status) =>
    request(`/work-orders/${encodeURIComponent(workOrderId)}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  analyticsSummary: () => request('/analytics/summary'),
  modelMetrics: () => request('/analytics/model-metrics'),
  downloadMaintenanceCsv: () =>
    download('/reports/maintenance.csv', 'doontime-maintenance-report.csv'),
}
