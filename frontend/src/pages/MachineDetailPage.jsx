import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import { EmptyState, NoticeState } from '../components/NoticeState'
import TemperatureChart from '../components/TemperatureChart'
import { api } from '../services/api'
import { createSimulationScheduler } from './simulation-scheduler.js'

const sensorMetrics = [
  ['Air temperature', 'air_temperature_k', 'K'],
  ['Process temperature', 'process_temperature_k', 'K'],
  ['Rotational speed', 'rotational_speed_rpm', 'rpm'],
  ['Torque', 'torque_nm', 'Nm'],
  ['Tool wear', 'tool_wear_min', 'min'],
]

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString()
}

export default function MachineDetailPage() {
  const { machineId } = useParams()
  const [result, setResult] = useState({ requestKey: '', status: 'loading', machine: null, readings: [], error: '' })
  const [refreshKey, setRefreshKey] = useState(0)
  const [simulating, setSimulating] = useState(false)
  const [simulationRequestPending, setSimulationRequestPending] = useState(false)
  const [simulationNotice, setSimulationNotice] = useState(null)
  const [simulationScheduler] = useState(() =>
    createSimulationScheduler({
      intervalMs: 5000,
      request: () => api.simulateReading(machineId),
      onPending: setSimulationRequestPending,
      onSuccess: () => {
        setSimulationNotice({
          tone: 'success',
          title: 'Simulated reading recorded',
          message: 'Machine history is being refreshed.',
        })
        setRefreshKey((key) => key + 1)
      },
      onError: (error, { periodic }) => {
        setSimulationNotice({
          tone: 'error',
          title: 'Simulation could not run',
          message: error.message,
        })
        if (periodic) setSimulating(false)
      },
    }),
  )
  const requestKey = `${machineId}:${refreshKey}`

  useEffect(() => {
    let active = true
    Promise.all([api.machine(machineId), api.readings(machineId, 50)])
      .then(([machineResponse, readingResponse]) => {
        if (!Array.isArray(readingResponse.items)) throw new Error('The API returned an invalid reading history.')
        if (active) {
          setResult({
            requestKey,
            status: 'ready',
            machine: machineResponse,
            readings: readingResponse.items,
            error: '',
          })
        }
      })
      .catch((loadError) => {
        if (active) {
          setResult({ requestKey, status: 'error', machine: null, readings: [], error: loadError.message })
        }
      })
    return () => { active = false }
  }, [machineId, refreshKey, requestKey])

  const isCurrent = result.requestKey === requestKey
  const status = isCurrent ? result.status : 'loading'
  const machine = isCurrent ? result.machine : null
  const readings = isCurrent ? result.readings : []
  const error = isCurrent ? result.error : ''
  const latest = readings[0]
  const chartReadings = [...readings].reverse()

  useEffect(() => {
    simulationScheduler.setRequest(() => api.simulateReading(machineId))
  }, [machineId, simulationScheduler])

  useEffect(() => {
    simulationScheduler.mount()
    return () => simulationScheduler.dispose()
  }, [simulationScheduler])

  useEffect(() => {
    if (!simulating) return undefined
    simulationScheduler.start()
    return () => simulationScheduler.stop()
  }, [machineId, simulating, simulationScheduler])

  function toggleSimulation() {
    if (simulating) {
      simulationScheduler.stop()
      setSimulating(false)
      setSimulationNotice({
        tone: 'neutral',
        title: 'Simulation stopped',
        message: 'Periodic sensor generation has stopped.',
      })
      return
    }
    setSimulationNotice({
      tone: 'neutral',
      title: 'Simulation running',
      message: 'A simulated reading will be generated every 5 seconds.',
    })
    setSimulating(true)
  }

  return (
    <>
      <PageHeader
        eyebrow="MACHINE DETAIL"
        title={machine?.name || 'Machine readings'}
        description={machine ? `${machine.machine_id} · Registered ${formatDate(machine.created_at)}` : `Equipment ID ${machineId}`}
        actions={
          <div className="header-action-group">
            <Link className="button button-secondary" to="/machines">← All machines</Link>
            <button
              className="button button-secondary"
              type="button"
              onClick={() => simulationScheduler.runOnce()}
              disabled={simulationRequestPending}
            >
              {simulationRequestPending ? 'Generating reading…' : 'Generate simulated reading'}
            </button>
            <button className="button button-primary" type="button" onClick={toggleSimulation}>
              {simulating ? 'Stop simulation' : 'Start 5-second simulation'}
            </button>
            <button className="button button-secondary" type="button" onClick={() => setRefreshKey((key) => key + 1)} disabled={status === 'loading'}>↻ Refresh</button>
          </div>
        }
      />
      {simulationNotice && (
        <NoticeState title={simulationNotice.title} tone={simulationNotice.tone}>
          {simulationNotice.message}
        </NoticeState>
      )}
      {error && <NoticeState title="Machine data could not be loaded" tone="error">{error}</NoticeState>}

      {latest ? (
        <>
          <div className="reading-meta">
            <span className="status-pill status-blue">Latest recorded reading</span>
            <span>Recorded {formatDate(latest.recorded_at)}</span>
            <span className={`source-pill source-${latest.data_source}`}>{latest.data_source}</span>
            <span>Product type {latest.type}</span>
          </div>
          <section className="sensor-metrics-grid">
            {sensorMetrics.map(([label, key, unit]) => (
              <article className="sensor-metric-card" key={key}>
                <span>{label}</span>
                <strong>{Number(latest[key]).toLocaleString(undefined, { maximumFractionDigits: 2 })}<small>{unit}</small></strong>
                <span className="sensor-metric-caption">Recorded sensor value</span>
              </article>
            ))}
          </section>
          <section className="panel chart-panel">
            <div className="panel-heading">
              <div><p className="eyebrow">RECORDED HISTORY</p><h2>Temperature readings</h2></div>
              <span className="panel-period">Kelvin · {readings.length} stored sample{readings.length === 1 ? '' : 's'}</span>
            </div>
            <div className="temperature-chart detail-chart">
              <TemperatureChart
                readings={chartReadings}
                machineLabels={chartReadings.map((reading) => new Date(reading.recorded_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }))}
              />
            </div>
          </section>
          <section className="panel table-panel">
            <div className="panel-heading">
              <div><p className="eyebrow">SENSOR LOG</p><h2>Recent readings</h2></div>
              <span className="panel-period">Newest first · {readings.length} max</span>
            </div>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Recorded at</th><th>Air (K)</th><th>Process (K)</th><th>Speed (rpm)</th><th>Torque (Nm)</th><th>Tool wear (min)</th><th>Source</th></tr></thead>
                <tbody>
                  {readings.slice(0, 10).map((reading) => (
                    <tr key={reading.reading_id}>
                      <td>{formatDate(reading.recorded_at)}</td>
                      <td>{Number(reading.air_temperature_k).toFixed(1)}</td>
                      <td>{Number(reading.process_temperature_k).toFixed(1)}</td>
                      <td>{Number(reading.rotational_speed_rpm).toLocaleString()}</td>
                      <td>{Number(reading.torque_nm).toFixed(1)}</td>
                      <td>{Number(reading.tool_wear_min).toFixed(0)}</td>
                      <td><span className={`source-pill source-${reading.data_source}`}>{reading.data_source}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      ) : status === 'ready' ? (
        <section className="panel"><EmptyState title="No sensor readings recorded" icon="⌁">The machine is registered, but there are no readings to display yet.</EmptyState></section>
      ) : status === 'loading' ? (
        <section className="panel table-loading"><span className="spinner" />Loading machine history…</section>
      ) : null}
    </>
  )
}
