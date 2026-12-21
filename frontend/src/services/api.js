const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')
const TOKEN_KEY = 'doontime.accessToken'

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

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {})
  if (options.body !== undefined) headers.set('Content-Type', 'application/json')
  const token = getAccessToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
    })
  } catch {
    throw new ApiError(
      'Cannot reach the DO0NTIME API. Check the backend connection and try again.',
      0,
      'network_error',
    )
  }

  const contentType = response.headers.get('content-type') || ''
  const body = contentType.includes('application/json')
    ? await response.json()
    : null
  if (!response.ok) {
    if (response.status === 401 && path !== '/auth/login') {
      clearAccessToken()
      window.dispatchEvent(new Event('doontime:unauthorized'))
    }
    throw new ApiError(
      body?.error?.message || `The API request failed (${response.status}).`,
      response.status,
      body?.error?.code,
    )
  }
  return body
}

async function download(path, filename) {
  const token = getAccessToken()
  const headers = new Headers()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  try {
    const response = await fetch(`${API_BASE_URL}${path}`, { headers })
    if (!response.ok) throw new ApiError('The report could not be downloaded.', response.status)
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
