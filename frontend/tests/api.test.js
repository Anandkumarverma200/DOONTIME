import assert from 'node:assert/strict'
import { afterEach, beforeEach, test } from 'node:test'
import { api, getAccessToken, setAccessToken } from '../src/services/api.js'
import { clearStoredCredentials, storeUser } from '../src/context/auth-storage.js'
import { isConfirmedLogout, logoutFailureMessage } from '../src/context/auth-context.js'

const originalFetch = globalThis.fetch
const originalSessionStorage = globalThis.sessionStorage
const originalWindow = globalThis.window
const originalSetTimeout = globalThis.setTimeout
let values
let events

beforeEach(() => {
  values = new Map()
  events = []
  globalThis.sessionStorage = {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, String(value)),
    removeItem: (key) => values.delete(key),
  }
  globalThis.window = {
    dispatchEvent: (event) => events.push(event.type),
  }
})

afterEach(() => {
  globalThis.fetch = originalFetch
  globalThis.sessionStorage = originalSessionStorage
  globalThis.window = originalWindow
  globalThis.setTimeout = originalSetTimeout
})

function jsonResponse(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

test('valid session response preserves the token and returns the user', async () => {
  setAccessToken('valid-token')
  globalThis.fetch = async (_url, options) => {
    assert.equal(options.headers.get('Authorization'), 'Bearer valid-token')
    return jsonResponse(200, { user: { user_id: 'user-1' } })
  }

  const response = await api.currentUser()

  assert.equal(response.user.user_id, 'user-1')
  assert.equal(getAccessToken(), 'valid-token')
  assert.deepEqual(events, [])
})

test('machine detail and reading-history API requests remain available', async () => {
  const urls = []
  globalThis.fetch = async (url) => {
    urls.push(url)
    return jsonResponse(200, url.endsWith('/readings?limit=50') ? { items: [] } : { machine_id: 'M001' })
  }

  const [machine, readings] = await Promise.all([
    api.machine('M001'),
    api.readings('M001', 50),
  ])

  assert.equal(machine.machine_id, 'M001')
  assert.deepEqual(readings.items, [])
  assert.deepEqual(urls.sort(), [
    '/api/v1/machines/M001',
    '/api/v1/machines/M001/readings?limit=50',
  ])
})

for (const [label, message] of [
  ['invalid token', 'Invalid token'],
  ['expired token', 'Token expired'],
]) {
  test(`${label} 401 clears credentials and emits unauthorized`, async () => {
    setAccessToken('stale-token')
    globalThis.fetch = async () => jsonResponse(401, {
      error: { code: 'invalid_token', message },
    })

    await assert.rejects(api.currentUser(), { status: 401, message })

    assert.equal(getAccessToken(), null)
    assert.deepEqual(events, ['doontime:unauthorized'])
  })
}

test('network failure preserves the token', async () => {
  setAccessToken('valid-token')
  globalThis.fetch = async () => {
    throw new TypeError('Network unavailable')
  }

  await assert.rejects(api.currentUser(), { status: 0, code: 'network_error' })

  assert.equal(getAccessToken(), 'valid-token')
  assert.deepEqual(events, [])
})

test('request timeout preserves the token', async () => {
  setAccessToken('valid-token')
  globalThis.setTimeout = (callback, delay, ...args) =>
    originalSetTimeout(callback, delay === 15_000 ? 0 : delay, ...args)
  globalThis.fetch = (_url, { signal }) => new Promise((_resolve, reject) => {
    signal.addEventListener(
      'abort',
      () => reject(new DOMException('Aborted', 'AbortError')),
      { once: true },
    )
  })

  await assert.rejects(api.currentUser(), { status: 0, code: 'timeout' })

  assert.equal(getAccessToken(), 'valid-token')
  assert.deepEqual(events, [])
})

for (const status of [500, 502, 503]) {
  test(`HTTP ${status} preserves the token`, async () => {
    setAccessToken('valid-token')
    globalThis.fetch = async () => jsonResponse(status, {
      error: { code: 'service_unavailable', message: 'Temporary failure' },
    })

    await assert.rejects(api.currentUser(), { status })

    assert.equal(getAccessToken(), 'valid-token')
    assert.deepEqual(events, [])
  })
}

test('CSV download handles unauthorized responses like regular requests', async () => {
  setAccessToken('expired-token')
  globalThis.fetch = async () => jsonResponse(401, {
    error: { code: 'invalid_token', message: 'Token expired' },
  })

  await assert.rejects(api.downloadMaintenanceCsv(), { status: 401 })

  assert.equal(getAccessToken(), null)
  assert.deepEqual(events, ['doontime:unauthorized'])
})

test('manual logout clears the token and cached user', () => {
  setAccessToken('valid-token')
  storeUser({ user_id: 'user-1' })

  clearStoredCredentials()

  assert.equal(getAccessToken(), null)
  assert.equal(sessionStorage.getItem('doontime.user'), null)
})

test('server logout uses the current bearer token', async () => {
  setAccessToken('logout-token')
  globalThis.fetch = async (_url, options) => {
    assert.equal(options.method, 'POST')
    assert.equal(options.headers.get('Authorization'), 'Bearer logout-token')
    return jsonResponse(200, { revoked: true })
  }

  const response = await api.logout()

  assert.equal(response.revoked, true)
  assert.equal(getAccessToken(), 'logout-token')
  assert.deepEqual(events, [])
})

test('logout backend error does not clear credentials or emit unauthorized', async () => {
  setAccessToken('logout-token')
  storeUser({ user_id: 'user-1' })
  globalThis.fetch = async () => jsonResponse(500, {
    error: { code: 'internal_server_error', message: 'Temporary failure' },
  })

  await assert.rejects(api.logout(), { status: 500 })

  assert.equal(getAccessToken(), 'logout-token')
  assert.equal(sessionStorage.getItem('doontime.user'), JSON.stringify({ user_id: 'user-1' }))
  assert.deepEqual(events, [])
})

test('logout backend unavailable does not clear credentials', async () => {
  setAccessToken('logout-token')
  storeUser({ user_id: 'user-1' })
  globalThis.fetch = async () => {
    throw new TypeError('Network unavailable')
  }

  await assert.rejects(api.logout(), { status: 0, code: 'network_error' })

  assert.equal(getAccessToken(), 'logout-token')
  assert.equal(sessionStorage.getItem('doontime.user'), JSON.stringify({ user_id: 'user-1' }))
  assert.deepEqual(events, [])
})

test('logout failure messages accurately warn that revocation is not confirmed', () => {
  assert.match(
    logoutFailureMessage({ status: 0, code: 'network_error' }),
    /backend is unavailable/,
  )
  assert.match(
    logoutFailureMessage({ status: 500 }),
    /may still be valid until it expires/,
  )
})

test('only an explicit revoked true response confirms logout', () => {
  assert.equal(isConfirmedLogout({ revoked: true }), true)
  assert.equal(isConfirmedLogout({ revoked: false }), false)
  assert.equal(isConfirmedLogout({}), false)
  assert.equal(isConfirmedLogout(null), false)
})
