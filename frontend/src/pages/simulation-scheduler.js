export function createSimulationScheduler({
  intervalMs,
  request,
  onPending,
  onSuccess,
  onError,
  setIntervalFn = setInterval,
  clearIntervalFn = clearInterval,
}) {
  let requestFunction = request
  let intervalId = null
  let active = false
  let disposed = false
  let inFlight = false
  let generation = 0

  async function execute(periodic) {
    if (disposed || inFlight || (periodic && !active)) return false

    inFlight = true
    const requestGeneration = generation
    onPending(true)
    try {
      const result = await requestFunction()
      if (!disposed && generation === requestGeneration) onSuccess(result)
      return true
    } catch (error) {
      if (!disposed && generation === requestGeneration) {
        onError(error, { periodic })
        if (periodic) stop()
      }
      return false
    } finally {
      inFlight = false
      if (!disposed && generation === requestGeneration) onPending(false)
    }
  }

  function start() {
    if (disposed || active) return
    active = true
    const timerGeneration = ++generation
    intervalId = setIntervalFn(() => {
      if (active && generation === timerGeneration) return execute(true)
      return undefined
    }, intervalMs)
  }

  function stop(notify = true) {
    if (!active && intervalId === null) return
    active = false
    generation += 1
    if (intervalId !== null) {
      clearIntervalFn(intervalId)
      intervalId = null
    }
    if (notify && !disposed && inFlight) onPending(false)
  }

  function dispose() {
    if (disposed) return
    disposed = true
    stop(false)
    generation += 1
  }

  function mount() {
    if (!disposed) return
    disposed = false
    generation += 1
  }

  return {
    start,
    stop,
    runOnce: () => execute(false),
    dispose,
    mount,
    setRequest: (nextRequest) => {
      requestFunction = nextRequest
    },
  }
}
