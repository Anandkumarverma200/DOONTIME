import assert from 'node:assert/strict'
import { test } from 'node:test'
import { createSimulationScheduler } from '../src/pages/simulation-scheduler.js'

function createFakeTimers() {
  let nextId = 0
  const callbacks = new Map()
  const allCallbacks = new Map()
  return {
    callbacks,
    allCallbacks,
    setIntervalFn(callback, intervalMs) {
      const id = ++nextId
      callbacks.set(id, { callback, intervalMs })
      allCallbacks.set(id, callback)
      return id
    },
    clearIntervalFn(id) {
      callbacks.delete(id)
    },
  }
}

function deferred() {
  let resolve
  let reject
  const promise = new Promise((resolvePromise, rejectPromise) => {
    resolve = resolvePromise
    reject = rejectPromise
  })
  return { promise, resolve, reject }
}

function createScheduler(overrides = {}) {
  const timers = createFakeTimers()
  const events = { pending: [], successes: [], errors: [] }
  const scheduler = createSimulationScheduler({
    intervalMs: 5000,
    request: async () => 'reading',
    onPending: (pending) => events.pending.push(pending),
    onSuccess: (result) => events.successes.push(result),
    onError: (error, options) => events.errors.push({ error, options }),
    setIntervalFn: timers.setIntervalFn,
    clearIntervalFn: timers.clearIntervalFn,
    ...overrides,
  })
  return { scheduler, timers, events }
}

test('periodic and one-shot calls share a single in-flight request guard', async () => {
  const pendingRequest = deferred()
  let requestCount = 0
  const { scheduler, timers } = createScheduler({
    request: () => {
      requestCount += 1
      return pendingRequest.promise
    },
  })
  scheduler.start()
  scheduler.start()
  const [timerId] = timers.callbacks.keys()
  const tick = timers.callbacks.get(timerId).callback()
  const overlappingTick = timers.callbacks.get(timerId).callback()
  const once = scheduler.runOnce()

  assert.equal(requestCount, 1)
  assert.equal(timers.callbacks.size, 1)

  pendingRequest.resolve('reading')
  await Promise.all([once, tick, overlappingTick])
  await timers.callbacks.get(timerId).callback()
  assert.equal(requestCount, 2)
  scheduler.dispose()
})

test('stopping clears the timer and ignores an in-flight result', async () => {
  const pendingRequest = deferred()
  const { scheduler, timers, events } = createScheduler({
    request: () => pendingRequest.promise,
  })
  scheduler.start()
  const [timerId] = timers.callbacks.keys()
  const tick = timers.callbacks.get(timerId).callback()

  scheduler.stop()
  assert.equal(timers.callbacks.size, 0)
  assert.deepEqual(events.pending, [true, false])
  await timers.allCallbacks.get(timerId)()
  assert.equal(events.successes.length, 0)
  assert.equal(events.errors.length, 0)

  pendingRequest.resolve('late reading')
  await tick
  assert.equal(events.successes.length, 0)
  scheduler.dispose()
})

test('periodic failure stops cleanly and a later start works', async () => {
  let requestCount = 0
  const { scheduler, timers, events } = createScheduler({
    request: async () => {
      requestCount += 1
      if (requestCount === 1) throw new Error('Temporary API failure')
      return 'reading'
    },
  })

  scheduler.start()
  let [timerId] = timers.callbacks.keys()
  await timers.callbacks.get(timerId).callback()
  assert.equal(timers.callbacks.size, 0)
  assert.equal(events.errors[0].error.message, 'Temporary API failure')

  scheduler.start()
  const [retryTimerId] = timers.callbacks.keys()
  await timers.callbacks.get(retryTimerId).callback()
  assert.equal(requestCount, 2)
  assert.deepEqual(events.successes, ['reading'])
  scheduler.dispose()
})

test('disposing clears timers and prevents late state callbacks', async () => {
  const pendingRequest = deferred()
  const { scheduler, timers, events } = createScheduler({
    request: () => pendingRequest.promise,
  })
  scheduler.start()
  const [timerId] = timers.callbacks.keys()
  const tick = timers.callbacks.get(timerId).callback()

  scheduler.dispose()
  assert.equal(timers.callbacks.size, 0)
  pendingRequest.resolve('late reading')
  await tick

  assert.deepEqual(events.successes, [])
  assert.deepEqual(events.errors, [])
  assert.deepEqual(events.pending, [true])
})

test('scheduler can be mounted again after a strict-mode cleanup cycle', async () => {
  const { scheduler, timers, events } = createScheduler()

  scheduler.mount()
  scheduler.dispose()
  scheduler.mount()
  scheduler.start()
  const [timerId] = timers.callbacks.keys()
  await timers.callbacks.get(timerId).callback()

  assert.deepEqual(events.successes, ['reading'])
  scheduler.dispose()
})
