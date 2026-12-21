import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import MetricCard from '../components/MetricCard'
import PageHeader from '../components/PageHeader'
import { EmptyState, NoticeState } from '../components/NoticeState'
import TemperatureChart from '../components/TemperatureChart'
import { api } from '../services/api'

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? '—'
    : date.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

export default function DashboardPage() {
  const [data, setData] = useState({ machines: [], latestReadings: [], workOrders: [] })
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    async function loadDashboard() {
      setStatus('loading')
      setError('')
      try {
        const response = await api.machines()
        const machines = response.items
        if (!Array.isArray(machines)) throw new Error('The API returned an invalid machine list.')
        const latestReadings = await Promise.all(
          machines.map(async (machine) => {
            const result = await api.readings(machine.machine_id, 1)
            if (!Array.isArray(result.items)) {
              throw new Error(`The API returned invalid readings for ${machine.machine_id}.`)
            }
            return { machine, reading: result.items[0] || null }
          }),
        )
        const workOrderResponse = await api.workOrders()
        if (!Array.isArray(workOrderResponse.items)) {
          throw new Error('The API returned an invalid work-order list.')
        }
        if (!active) return
        setData({ machines, latestReadings, workOrders: workOrderResponse.items })
        setStatus('ready')
      } catch (loadError) {
        if (!active) return
        setError(loadError.message)
        setStatus('error')
      }
    }
    loadDashboard()
    return () => { active = false }
  }, [refreshKey])

  const reporting = data.latestReadings.filter(({ reading }) => reading)
  const chartReadings = reporting.slice(0, 12)
  const activeWorkOrders = data.workOrders.filter(
    (workOrder) => workOrder.status !== 'completed',
  ).length

  return (
    <>
      <PageHeader
        eyebrow="OVERVIEW"
        title="Operations dashboard"
        description="A clear view of registered equipment and the latest reported sensor data."
        actions={
          <button
            className="button button-secondary"
            type="button"
            onClick={() => setRefreshKey((key) => key + 1)}
            disabled={status === 'loading'}
          >
            <span className={status === 'loading' ? 'spin-icon' : ''}>↻</span>
            Refresh data
          </button>
        }
      />

      {status === 'error' && (
        <NoticeState title="Dashboard data could not be loaded" tone="error">
          {error}
        </NoticeState>
      )}

      <section className="metrics-grid" aria-label="Operational metrics">
        <MetricCard
          label="Registered machines"
          value={status === 'ready' ? data.machines.length.toLocaleString() : '—'}
          detail="From the authenticated machine registry"
          icon="M"
          tone="blue"
        />
        <MetricCard
          label="Machines reporting"
          value={status === 'ready' ? reporting.length.toLocaleString() : '—'}
          detail="At least one recorded sensor reading"
          icon="S"
          tone="green"
        />
        <MetricCard
          label="Failure predictions"
          value="LIVE"
          detail="Latest model results are available through the API"
          icon="AI"
          tone="violet"
        />
        <MetricCard
          label="Active work orders"
          value={status === 'ready' ? activeWorkOrders.toLocaleString() : '—'}
          detail="Pending or in-progress maintenance"
          icon="WO"
          tone="amber"
          unavailable
        />
      </section>

      <section className="dashboard-grid">
        <article className="panel chart-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">SENSOR SNAPSHOT</p>
              <h2>Latest temperature readings</h2>
            </div>
            <span className="panel-period">Latest per machine · Kelvin</span>
          </div>
          {status === 'loading' ? (
            <div className="chart-placeholder"><span className="spinner" />Loading readings…</div>
          ) : chartReadings.length ? (
            <div className="temperature-chart">
              <TemperatureChart
                readings={chartReadings.map(({ reading }) => reading)}
                machineLabels={chartReadings.map(({ machine }) => machine.machine_id)}
              />
            </div>
          ) : (
            <EmptyState
              title={status === 'ready' && !data.machines.length ? 'No machines registered' : 'No sensor readings yet'}
              icon="⌁"
            >
              Register a machine and submit a labeled reading to populate this chart.
            </EmptyState>
          )}
          {chartReadings.length > 0 && (
            <p className="chart-caption">Showing actual latest readings from {chartReadings.length} machine{chartReadings.length === 1 ? '' : 's'}.</p>
          )}
        </article>

        <article className="panel readiness-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">SYSTEM READINESS</p>
              <h2>Integration status</h2>
            </div>
            <span className="readiness-icon">✓</span>
          </div>
          <div className="readiness-list">
            <div className="readiness-row">
              <span className="readiness-indicator ready" />
              <span><strong>Machine registry</strong><small>Connected to authenticated API</small></span>
              <span className="readiness-state">READY</span>
            </div>
            <div className="readiness-row">
              <span className="readiness-indicator ready" />
              <span><strong>Sensor ingestion</strong><small>Recorded readings only</small></span>
              <span className="readiness-state">READY</span>
            </div>
            <div className="readiness-row">
              <span className="readiness-indicator ready" />
              <span><strong>AI predictions</strong><small>Random Forest and anomaly results stored</small></span>
              <span className="readiness-state">READY</span>
            </div>
            <div className="readiness-row">
              <span className="readiness-indicator ready" />
              <span><strong>Maintenance workflow</strong><small>Automatic creation and status updates</small></span>
              <span className="readiness-state">READY</span>
            </div>
          </div>
          <Link className="panel-link" to="/machines">Open machine monitoring <span>→</span></Link>
        </article>
      </section>

      <section className="panel table-panel">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">EQUIPMENT REGISTRY</p>
            <h2>Machine overview</h2>
          </div>
          <Link className="panel-link panel-link-inline" to="/machines">View all <span>→</span></Link>
        </div>
        {status === 'loading' ? (
          <div className="table-loading"><span className="spinner" />Loading registered machines…</div>
        ) : data.machines.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Machine</th><th>Latest signal</th><th>Data source</th><th>Last recorded</th><th /></tr>
              </thead>
              <tbody>
                {data.latestReadings.slice(0, 6).map(({ machine, reading }) => (
                  <tr key={machine.machine_id}>
                    <td>
                      <span className="machine-cell">
                        <span className="machine-avatar">M</span>
                        <span><strong>{machine.name}</strong><small>{machine.machine_id}</small></span>
                      </span>
                    </td>
                    <td>{reading ? `${Number(reading.air_temperature_k).toFixed(1)} K / ${Number(reading.process_temperature_k).toFixed(1)} K` : <span className="muted">No readings</span>}</td>
                    <td>{reading ? <span className={`source-pill source-${reading.data_source}`}>{reading.data_source}</span> : '—'}</td>
                    <td>{reading ? formatDate(reading.recorded_at) : '—'}</td>
                    <td><Link className="table-action" to={`/machines/${encodeURIComponent(machine.machine_id)}`}>Details →</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : status === 'ready' ? (
          <EmptyState title="Your machine list is empty" icon="M">
            Add equipment in Machine monitoring. This dashboard will display registered machines and their actual readings.
          </EmptyState>
        ) : null}
      </section>
    </>
  )
}
