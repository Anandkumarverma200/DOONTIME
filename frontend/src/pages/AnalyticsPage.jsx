import { useEffect, useState } from 'react'
import PageHeader from '../components/PageHeader'
import MetricCard from '../components/MetricCard'
import { EmptyState, NoticeState } from '../components/NoticeState'
import { api } from '../services/api'

const SUMMARY_FIELDS = [
  'registered_machines',
  'sensor_readings',
  'predictions',
  'critical_predictions',
  'anomalies',
  'work_orders',
  'active_work_orders',
  'completed_work_orders',
]

function isObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

function normalizeSummary(response) {
  if (!isObject(response)) {
    throw new Error('The API returned an invalid analytics summary.')
  }
  return Object.fromEntries(
    SUMMARY_FIELDS.map((field) => [
      field,
      Number.isSafeInteger(response[field]) && response[field] >= 0
        ? response[field]
        : null,
    ]),
  )
}

function normalizeMetrics(response) {
  if (!isObject(response)) {
    throw new Error('The API returned invalid model metrics.')
  }
  return {
    failure: isObject(response.failure) ? response.failure : null,
    anomaly: isObject(response.anomaly) ? response.anomaly : null,
  }
}

function formatCount(value) {
  return Number.isSafeInteger(value) && value >= 0
    ? value.toLocaleString()
    : 'N/A'
}

function percent(value) {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 1
    ? `${(value * 100).toFixed(1)}%`
    : 'N/A'
}

function createRequestState() {
  return { status: 'loading', data: null, error: '' }
}

export default function AnalyticsPage() {
  const [summaryState, setSummaryState] = useState(createRequestState)
  const [metricsState, setMetricsState] = useState(createRequestState)
  const [csvState, setCsvState] = useState({ status: 'idle', message: '' })
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    api.analyticsSummary()
      .then(normalizeSummary)
      .then((data) => {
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

    api.modelMetrics()
      .then(normalizeMetrics)
      .then((data) => {
        if (active) setMetricsState({ status: 'ready', data, error: '' })
      })
      .catch((loadError) => {
        if (active) {
          setMetricsState((current) => ({
            ...current,
            status: 'error',
            error: loadError.message,
          }))
        }
      })

    return () => { active = false }
  }, [refreshKey])

  async function downloadCsv() {
    setCsvState({ status: 'loading', message: '' })
    try {
      await api.downloadMaintenanceCsv()
      setCsvState({
        status: 'success',
        message: 'Maintenance CSV download started.',
      })
    } catch (downloadError) {
      setCsvState({ status: 'error', message: downloadError.message })
    }
  }

  function refreshAnalytics() {
    setSummaryState((current) => ({ ...current, status: 'loading', error: '' }))
    setMetricsState((current) => ({ ...current, status: 'loading', error: '' }))
    setRefreshKey((key) => key + 1)
  }

  const summary = summaryState.data
  const metrics = metricsState.data

  return (
    <>
      <PageHeader
        eyebrow="OPERATIONAL INSIGHTS"
        title="Analytics & reports"
        description="Operational API aggregates and model evaluation summaries."
        actions={
          <div className="header-action-group">
            <button className="button button-secondary" type="button" onClick={() => window.print()}>Export PDF view</button>
            <button
              className="button button-secondary"
              type="button"
              onClick={downloadCsv}
              disabled={csvState.status === 'loading'}
            >
              {csvState.status === 'loading' ? 'Preparing CSV…' : 'Export maintenance CSV'}
            </button>
            <button
              className="button button-secondary"
              type="button"
              onClick={refreshAnalytics}
              disabled={summaryState.status === 'loading' || metricsState.status === 'loading'}
            >
              ↻ Refresh
            </button>
          </div>
        }
      />

      {summaryState.error && (
        <NoticeState title="Operational summary unavailable" tone="error">
          {summaryState.error}
        </NoticeState>
      )}
      {metricsState.error && (
        <NoticeState title="Model metrics unavailable" tone="error">
          {metricsState.error}
        </NoticeState>
      )}
      {csvState.message && (
        <NoticeState
          title={csvState.status === 'error' ? 'CSV export failed' : 'CSV export ready'}
          tone={csvState.status === 'error' ? 'error' : 'success'}
        >
          {csvState.message}
        </NoticeState>
      )}

      {summaryState.status === 'loading' && !summary ? (
        <section className="panel table-loading"><span className="spinner" />Loading operational summary…</section>
      ) : summary ? (
        <>
          <section className="metrics-grid" aria-label="Analytics metrics">
            <MetricCard label="Registered machines" value={formatCount(summary.registered_machines)} detail="Current machine registry" icon="M" tone="blue" />
            <MetricCard label="Stored readings" value={formatCount(summary.sensor_readings)} detail="All recorded sensor observations" icon="S" tone="green" />
            <MetricCard label="Anomaly flags" value={formatCount(summary.anomalies)} detail="Stored Isolation Forest flags" icon="AN" tone="violet" />
            <MetricCard label="Active work orders" value={formatCount(summary.active_work_orders)} detail="Pending or in-progress maintenance" icon="WO" tone="amber" />
          </section>

          <section className="dashboard-grid">
            <article className="panel">
              <div className="panel-heading"><div><p className="eyebrow">APPLICATION ACTIVITY</p><h2>Operational summary</h2></div></div>
              <div className="readiness-list">
                <div className="readiness-row"><span className="readiness-indicator ready" /><span><strong>Predictions stored</strong><small>Model outputs from the API</small></span><span className="readiness-state">{formatCount(summary.predictions)}</span></div>
                <div className="readiness-row"><span className="readiness-indicator pending" /><span><strong>Critical predictions</strong><small>Stored results in the CRITICAL category</small></span><span className="readiness-state pending-text">{formatCount(summary.critical_predictions)}</span></div>
                <div className="readiness-row"><span className="readiness-indicator ready" /><span><strong>Completed work orders</strong><small>Persisted maintenance history</small></span><span className="readiness-state">{formatCount(summary.completed_work_orders)}</span></div>
              </div>
            </article>
            <article className="panel">
              <div className="panel-heading"><div><p className="eyebrow">MODEL EVALUATION</p><h2>Random Forest metrics</h2></div></div>
              {metricsState.status === 'loading' && !metrics ? (
                <div className="table-loading"><span className="spinner" />Loading failure-model metrics…</div>
              ) : metrics?.failure ? (
                <div className="readiness-list">
                  <div className="readiness-row"><span className="readiness-indicator ready" /><span><strong>Accuracy</strong><small>Held-out test set</small></span><span className="readiness-state">{percent(metrics.failure.accuracy)}</span></div>
                  <div className="readiness-row"><span className="readiness-indicator ready" /><span><strong>Recall</strong><small>Failure-class recall</small></span><span className="readiness-state">{percent(metrics.failure.recall)}</span></div>
                  <div className="readiness-row"><span className="readiness-indicator ready" /><span><strong>F1-score</strong><small>Failure-class F1</small></span><span className="readiness-state">{percent(metrics.failure.f1)}</span></div>
                  <div className="readiness-row"><span className="readiness-indicator ready" /><span><strong>ROC-AUC</strong><small>Held-out rank quality</small></span><span className="readiness-state">{percent(metrics.failure.roc_auc)}</span></div>
                </div>
              ) : (
                <EmptyState title="Failure-model metrics unavailable" icon="AI">
                  The metrics response did not include a failure-model summary.
                </EmptyState>
              )}
            </article>
          </section>

          <section className="panel">
            <div className="panel-heading"><div><p className="eyebrow">ANOMALY MODEL</p><h2>Isolation Forest summary</h2></div></div>
            {metricsState.status === 'loading' && !metrics ? (
              <div className="table-loading"><span className="spinner" />Loading anomaly-model metrics…</div>
            ) : metrics?.anomaly ? (
              <div className="readiness-list">
                <div className="readiness-row"><span className="readiness-indicator pending" /><span><strong>Training rows</strong><small>In-sample descriptive count</small></span><span className="readiness-state">{formatCount(metrics.anomaly.rows)}</span></div>
                <div className="readiness-row"><span className="readiness-indicator pending" /><span><strong>Dataset flags</strong><small>No ground-truth anomaly labels</small></span><span className="readiness-state">{formatCount(metrics.anomaly.flagged_rows)}</span></div>
              </div>
            ) : (
              <EmptyState title="Anomaly-model metrics unavailable" icon="AN">
                The metrics response did not include an anomaly-model summary.
              </EmptyState>
            )}
            <NoticeState title="Model limitations" tone="neutral">
              Random Forest outputs are benchmark estimates, not guarantees. Isolation Forest counts are in-sample descriptive results, not verified anomalies.
            </NoticeState>
          </section>
          {summary.sensor_readings === 0 && summary.predictions === 0 && (
            <NoticeState title="No operational readings yet" tone="neutral">
              Machine and model totals reflect the API response; recorded sensor observations have not been added yet.
            </NoticeState>
          )}
        </>
      ) : null}
    </>
  )
}
