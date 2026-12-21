import { useEffect, useState } from 'react'
import PageHeader from '../components/PageHeader'
import MetricCard from '../components/MetricCard'
import { NoticeState } from '../components/NoticeState'
import { api } from '../services/api'

export default function AnalyticsPage() {
  const [summary, setSummary] = useState(null)
  const [metrics, setMetrics] = useState(null)
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    Promise.all([api.analyticsSummary(), api.modelMetrics()])
      .then(([summaryResponse, metricsResponse]) => {
        if (!active) return
        setSummary(summaryResponse)
        setMetrics(metricsResponse)
        setStatus('ready')
      })
      .catch((loadError) => {
        if (!active) return
        setError(loadError.message)
        setStatus('error')
      })
    return () => { active = false }
  }, [refreshKey])

  async function downloadCsv() {
    try {
      await api.downloadMaintenanceCsv()
    } catch (downloadError) {
      setError(downloadError.message)
    }
  }

  const percent = (value) =>
    typeof value === 'number' ? `${(value * 100).toFixed(1)}%` : '—'

  return (
    <>
      <PageHeader
        eyebrow="OPERATIONAL INSIGHTS"
        title="Analytics & reports"
        description="Real application aggregates and held-out ML evaluation metrics."
        actions={
          <div className="header-action-group">
            <button className="button button-secondary" type="button" onClick={() => window.print()}>Export PDF view</button>
            <button className="button button-secondary" type="button" onClick={downloadCsv}>Export maintenance CSV</button>
            <button className="button button-secondary" type="button" onClick={() => setRefreshKey((key) => key + 1)} disabled={status === 'loading'}>↻ Refresh</button>
          </div>
        }
      />
      {error && <NoticeState title="Analytics could not be loaded" tone="error">{error}</NoticeState>}
      {status === 'loading' ? (
        <section className="panel table-loading"><span className="spinner" />Loading analytics…</section>
      ) : summary ? (
        <>
          <section className="metrics-grid" aria-label="Analytics metrics">
            <MetricCard label="Registered machines" value={summary.registered_machines.toLocaleString()} detail="Current machine registry" icon="M" tone="blue" />
            <MetricCard label="Stored readings" value={summary.sensor_readings.toLocaleString()} detail="All recorded sensor observations" icon="S" tone="green" />
            <MetricCard label="Anomalies" value={summary.anomalies.toLocaleString()} detail="Isolation Forest flags in stored results" icon="AN" tone="violet" />
            <MetricCard label="Active work orders" value={summary.active_work_orders.toLocaleString()} detail="Pending or in-progress maintenance" icon="WO" tone="amber" />
          </section>

          <section className="dashboard-grid">
            <article className="panel">
              <div className="panel-heading"><div><p className="eyebrow">APPLICATION ACTIVITY</p><h2>Operational summary</h2></div></div>
              <div className="readiness-list">
                <div className="readiness-row"><span className="readiness-indicator ready" /><span><strong>Predictions stored</strong><small>{summary.predictions} total model outputs</small></span><span className="readiness-state">{summary.predictions}</span></div>
                <div className="readiness-row"><span className="readiness-indicator pending" /><span><strong>Critical predictions</strong><small>Stored benchmark outputs in CRITICAL category</small></span><span className="readiness-state pending-text">{summary.critical_predictions}</span></div>
                <div className="readiness-row"><span className="readiness-indicator ready" /><span><strong>Maintenance history</strong><small>{summary.completed_work_orders} completed work orders</small></span><span className="readiness-state">{summary.completed_work_orders}</span></div>
              </div>
            </article>
            <article className="panel">
              <div className="panel-heading"><div><p className="eyebrow">MODEL EVALUATION</p><h2>Random Forest metrics</h2></div></div>
              {metrics?.failure ? (
                <div className="readiness-list">
                  <div className="readiness-row"><span className="readiness-indicator ready" /><span><strong>Accuracy</strong><small>Held-out test set</small></span><span className="readiness-state">{percent(metrics.failure.accuracy)}</span></div>
                  <div className="readiness-row"><span className="readiness-indicator ready" /><span><strong>Recall</strong><small>Failure-class recall</small></span><span className="readiness-state">{percent(metrics.failure.recall)}</span></div>
                  <div className="readiness-row"><span className="readiness-indicator ready" /><span><strong>F1-score</strong><small>Failure-class F1</small></span><span className="readiness-state">{percent(metrics.failure.f1)}</span></div>
                  <div className="readiness-row"><span className="readiness-indicator ready" /><span><strong>ROC-AUC</strong><small>Held-out rank quality</small></span><span className="readiness-state">{percent(metrics.failure.roc_auc)}</span></div>
                </div>
              ) : null}
            </article>
          </section>

          <section className="panel">
            <div className="panel-heading"><div><p className="eyebrow">ANOMALY MODEL</p><h2>Isolation Forest summary</h2></div></div>
            {metrics?.anomaly ? (
              <div className="readiness-list">
                <div className="readiness-row"><span className="readiness-indicator pending" /><span><strong>Training rows</strong><small>In-sample descriptive count</small></span><span className="readiness-state">{metrics.anomaly.rows.toLocaleString()}</span></div>
                <div className="readiness-row"><span className="readiness-indicator pending" /><span><strong>Dataset flags</strong><small>No ground-truth anomaly labels</small></span><span className="readiness-state">{metrics.anomaly.flagged_rows.toLocaleString()}</span></div>
              </div>
            ) : null}
            <NoticeState title="Model limitations" tone="neutral">
              The Random Forest score is a benchmark estimate, not a guarantee. Isolation Forest counts are in-sample descriptive results, not verified anomalies.
            </NoticeState>
          </section>
        </>
      ) : null}
    </>
  )
}
