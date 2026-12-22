import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import MetricCard from '../components/MetricCard'
import PageHeader from '../components/PageHeader'
import { EmptyState, NoticeState } from '../components/NoticeState'
import TemperatureChart from '../components/TemperatureChart'
import { api } from '../services/api'

const SUMMARY_COUNT_FIELDS = [
  'registered_machines',
  'sensor_readings',
  'predictions',
  'critical_predictions',
  'work_orders',
  'active_work_orders',
  'completed_work_orders',
]

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? '—'
    : date.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

function normalizeSummary(response) {
  if (!response || typeof response !== 'object' || Array.isArray(response)) {
    throw new Error('The API returned an invalid analytics summary.')
  }

  const counts = {}
  const missingFields = []
  for (const field of SUMMARY_COUNT_FIELDS) {
    const value = response[field]
    if (Number.isSafeInteger(value) && value >= 0) {
      counts[field] = value
    } else {
      counts[field] = null
      missingFields.push(field)
    }
  }

  const latestReadings = Array.isArray(response.latest_readings)
    ? response.latest_readings
    : null
  if (latestReadings === null) missingFields.push('latest_readings')

  return {
    counts,
    latestReadings,
    warning: missingFields.length
      ? `Some analytics data is missing or invalid: ${missingFields.join(', ')}.`
      : '',
  }
}

function formatCount(value, requestStatus) {
  if (Number.isSafeInteger(value) && value >= 0) return value.toLocaleString()
  return requestStatus === 'loading' ? '…' : 'N/A'
}

function getReadiness(requestStatus, count) {
  if (requestStatus === 'loading') return count === null ? 'CHECKING' : 'DEGRADED'
  if (requestStatus === 'error') return count === null ? 'UNAVAILABLE' : 'DEGRADED'
  if (!Number.isSafeInteger(count) || count < 0) return 'UNAVAILABLE'
  return count > 0 ? 'READY' : 'DEGRADED'
}

function getReadinessDetail(status, count, requestStatus, readyMessage, emptyMessage) {
  if (status === 'READY') return readyMessage(count)
  if (status === 'DEGRADED' && requestStatus !== 'ready') {
    return 'Showing the last valid result while the API request is unavailable.'
  }
  if (status === 'DEGRADED' && count === 0) return emptyMessage
  if (status === 'CHECKING') return 'Waiting for an API response.'
  return 'No valid API response is available.'
}

function ReadinessRow({ label, detail, status }) {
  const statusClass = status.toLowerCase()
  return (
    <div className="readiness-row">
      <span className={`readiness-indicator ${statusClass}`} />
      <span><strong>{label}</strong><small>{detail}</small></span>
      <span className={`readiness-state ${statusClass}-text`}>{status}</span>
    </div>
  )
}

function createRequestState() {
  return { status: 'loading', data: null, error: '' }
}

export default function DashboardPage() {
  const [summaryState, setSummaryState] = useState(createRequestState)
  const [machinesState, setMachinesState] = useState(createRequestState)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    api.analyticsSummary()
      .then((response) => {
        const data = normalizeSummary(response)
        if (active) setSummaryState({ status: 'ready', data, error: '' })
      })
      .catch((loadError) => {
        if (active) {
          setSummaryState((current) => ({
            ...current,
            status: 'error',
            error: loadError.message,
          }))
        }
      })

    api.machines()
      .then((response) => {
        if (!Array.isArray(response.items)) {
          throw new Error('The API returned an invalid machine list.')
        }
        if (active) setMachinesState({ status: 'ready', data: response.items, error: '' })
      })
      .catch((loadError) => {
        if (active) {
          setMachinesState((current) => ({
            ...current,
            status: 'error',
            error: loadError.message,
          }))
        }
      })

    return () => {
      active = false
    }
  }, [refreshKey])

  function refreshDashboard() {
    setSummaryState((current) => ({ ...current, status: 'loading', error: '' }))
    setMachinesState((current) => ({ ...current, status: 'loading', error: '' }))
    setRefreshKey((key) => key + 1)
  }

  const summary = summaryState.data
  const machines = machinesState.data
  const summaryCounts = summary?.counts
  const machineCount = machines !== null
    ? machines.length
    : summaryCounts?.registered_machines ?? null
  const machineCountStatus = machines !== null
    ? machinesState.status
    : summaryState.status

  const latestReadings = summary?.latestReadings ?? null
  const readingsByMachine = useMemo(() => {
    const result = new Map()
    for (const reading of latestReadings ?? []) {
      if (
        reading &&
        typeof reading.machine_id === 'string' &&
        !result.has(reading.machine_id)
      ) {
        result.set(reading.machine_id, reading)
      }
    }
    return result
  }, [latestReadings])

  const chartReadings = [...readingsByMachine.values()].slice(0, 12).reverse()
  const machineRows = machines !== null
    ? machines.map((machine) => ({
        machine,
        reading: readingsByMachine.get(machine.machine_id) ?? null,
      }))
    : chartReadings.map((reading) => ({
        machine: { machine_id: reading.machine_id, name: reading.machine_id },
        reading,
      }))

  const readiness = [
    {
      label: 'Machine registry',
      count: machineCount,
      requestStatus: machinesState.status,
      readyMessage: (count) => `${count.toLocaleString()} machine${count === 1 ? '' : 's'} reported by the API.`,
      emptyMessage: 'The registry API responded, but no machines are registered.',
    },
    {
      label: 'Sensor readings',
      count: summaryCounts?.sensor_readings ?? null,
      requestStatus: summaryState.status,
      readyMessage: (count) => `${count.toLocaleString()} stored readings reported.`,
      emptyMessage: 'The analytics API responded, but no readings are stored.',
    },
    {
      label: 'Failure predictions',
      count: summaryCounts?.predictions ?? null,
      requestStatus: summaryState.status,
      readyMessage: (count) => `${count.toLocaleString()} prediction results reported.`,
      emptyMessage: 'The analytics API responded, but no predictions are stored.',
    },
    {
      label: 'Maintenance workflow',
      count: summaryCounts?.work_orders ?? null,
      requestStatus: summaryState.status,
      readyMessage: (count) => `${count.toLocaleString()} work orders reported.`,
      emptyMessage: 'The analytics API responded, but no work orders are stored.',
    },
  ].map((item) => ({
    ...item,
    status: getReadiness(item.requestStatus, item.count),
  }))

  const readinessStatuses = readiness.map((item) => item.status)
  const overallReadiness = readinessStatuses.includes('UNAVAILABLE')
    ? 'UNAVAILABLE'
    : readinessStatuses.includes('CHECKING')
      ? 'CHECKING'
      : readinessStatuses.includes('DEGRADED')
        ? 'DEGRADED'
        : 'READY'

  const summaryNotice = summaryState.error || summary?.warning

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
            onClick={refreshDashboard}
            disabled={summaryState.status === 'loading' || machinesState.status === 'loading'}
          >
            <span className={summaryState.status === 'loading' || machinesState.status === 'loading' ? 'spin-icon' : ''}>↻</span>
            Refresh data
          </button>
        }
      />

      {summaryNotice && (
        <NoticeState
          title={summaryState.status === 'error' ? 'Analytics summary unavailable' : 'Some dashboard data is unavailable'}
          tone="error"
        >
          {summaryNotice}
        </NoticeState>
      )}
      {machinesState.error && (
        <NoticeState title="Machine list unavailable" tone="error">
          {machinesState.error}
        </NoticeState>
      )}

      <section className="metrics-grid" aria-label="Operational metrics">
        <MetricCard
          label="Total machines"
          value={formatCount(machineCount, machineCountStatus)}
          detail="Current machine registry"
          icon="M"
          tone="blue"
        />
        <MetricCard
          label="Total sensor readings"
          value={formatCount(summaryCounts?.sensor_readings ?? null, summaryState.status)}
          detail="All stored sensor observations"
          icon="S"
          tone="green"
        />
        <MetricCard
          label="Total predictions"
          value={formatCount(summaryCounts?.predictions ?? null, summaryState.status)}
          detail="Stored model results"
          icon="AI"
          tone="violet"
        />
        <MetricCard
          label="Critical predictions"
          value={formatCount(summaryCounts?.critical_predictions ?? null, summaryState.status)}
          detail="Predictions classified as critical"
          icon="!"
          tone="red"
        />
        <MetricCard
          label="Active work orders"
          value={formatCount(summaryCounts?.active_work_orders ?? null, summaryState.status)}
          detail="Pending or in-progress maintenance"
          icon="WO"
          tone="amber"
        />
        <MetricCard
          label="Completed work orders"
          value={formatCount(summaryCounts?.completed_work_orders ?? null, summaryState.status)}
          detail="Completed maintenance work"
          icon="✓"
          tone="green"
        />
      </section>

      <section className="dashboard-grid">
        <article className="panel chart-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">SENSOR SNAPSHOT</p>
              <h2>Latest temperature readings</h2>
            </div>
            <span className="panel-period">Recent machine sample · Kelvin</span>
          </div>
          {summaryState.status === 'loading' && !summary ? (
            <div className="chart-placeholder"><span className="spinner" />Loading readings…</div>
          ) : latestReadings === null ? (
            <NoticeState title="Reading snapshot unavailable" tone="error">
              The analytics response did not include a valid recent-reading sample.
            </NoticeState>
          ) : chartReadings.length ? (
            <div className="temperature-chart">
              <TemperatureChart
                readings={chartReadings}
                machineLabels={chartReadings.map((reading) => reading.machine_id)}
              />
            </div>
          ) : (
            <EmptyState
              title={summaryCounts?.sensor_readings === 0 ? 'No sensor readings yet' : 'No recent readings in sample'}
              icon="⌁"
            >
              {summaryCounts?.sensor_readings === 0
                ? 'Register a machine and submit a labeled reading to populate this chart.'
                : 'The API reports stored readings, but none were included in the recent chart sample.'}
            </EmptyState>
          )}
          {chartReadings.length > 0 && (
            <p className="chart-caption">
              Showing the latest available readings for {chartReadings.length} machine{chartReadings.length === 1 ? '' : 's'}.
            </p>
          )}
        </article>

        <article className="panel readiness-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">SYSTEM READINESS</p>
              <h2>Integration status</h2>
            </div>
            <span className={`readiness-state ${overallReadiness.toLowerCase()}-text`}>
              {overallReadiness}
            </span>
          </div>
          <div className="readiness-list">
            {readiness.map((item) => (
              <ReadinessRow
                key={item.label}
                label={item.label}
                status={item.status}
                detail={getReadinessDetail(
                  item.status,
                  item.count,
                  item.requestStatus,
                  item.readyMessage,
                  item.emptyMessage,
                )}
              />
            ))}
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
        {machinesState.status === 'loading' && machines === null ? (
          <div className="table-loading"><span className="spinner" />Loading registered machines…</div>
        ) : machineRows.length ? (
          <>
            {machines === null && (
              <p className="chart-caption">Showing only machines in the recent reading sample; the full registry is unavailable.</p>
            )}
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Machine</th><th>Latest signal</th><th>Data source</th><th>Last recorded</th><th /></tr>
                </thead>
                <tbody>
                  {machineRows.slice(0, 6).map(({ machine, reading }) => (
                    <tr key={machine.machine_id}>
                      <td>
                        <span className="machine-cell">
                          <span className="machine-avatar">M</span>
                          <span><strong>{machine.name}</strong><small>{machine.machine_id}</small></span>
                        </span>
                      </td>
                      <td>{reading ? `${Number(reading.air_temperature_k).toFixed(1)} K / ${Number(reading.process_temperature_k).toFixed(1)} K` : <span className="muted">No reading in recent sample</span>}</td>
                      <td>{reading ? <span className={`source-pill source-${reading.data_source}`}>{reading.data_source}</span> : '—'}</td>
                      <td>{reading ? formatDate(reading.recorded_at) : '—'}</td>
                      <td><Link className="table-action" to={`/machines/${encodeURIComponent(machine.machine_id)}`}>Details →</Link></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : machinesState.status === 'ready' ? (
          <EmptyState title="Your machine list is empty" icon="M">
            Add equipment in Machine monitoring. This dashboard will display registered machines and their actual readings.
          </EmptyState>
        ) : (
          <EmptyState title="Machine data is unavailable" icon="M">
            The machine registry request failed and there are no recent readings to show.
          </EmptyState>
        )}
      </section>
    </>
  )
}
