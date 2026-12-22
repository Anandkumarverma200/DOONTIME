import { useEffect, useState } from 'react'
import PageHeader from '../components/PageHeader'
import { EmptyState, NoticeState } from '../components/NoticeState'
import { api } from '../services/api'

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString()
}

export default function AnomaliesPage() {
  const [items, setItems] = useState([])
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    api.anomalies(null, 100)
      .then((response) => {
        if (!Array.isArray(response.items)) throw new Error('The API returned an invalid anomaly list.')
        if (active) {
          setItems(response.items)
          setStatus('ready')
          setError('')
        }
      })
      .catch((loadError) => {
        if (active) {
          setError(loadError.message)
          setStatus('error')
        }
      })
    return () => { active = false }
  }, [refreshKey])

  function refreshAnomalies() {
    setStatus('loading')
    setError('')
    setRefreshKey((key) => key + 1)
  }

  return (
    <>
      <PageHeader
        eyebrow="OPERATING BEHAVIOR"
        title="Anomaly detection"
        description="Unusual operating patterns identified separately from failure risk."
        actions={<button className="button button-secondary" type="button" onClick={refreshAnomalies} disabled={status === 'loading'}>↻ Refresh</button>}
      />
      <NoticeState title="Anomaly is not failure prediction" tone="neutral">
        Isolation Forest flags unusual sensor patterns. It does not estimate failure probability or provide confirmed real-world anomalies.
      </NoticeState>
      {error && <NoticeState title="Anomaly results could not be loaded" tone="error">{error}</NoticeState>}
      <section className="panel table-panel">
        <div className="panel-heading">
          <div><p className="eyebrow">DETECTION HISTORY</p><h2>Recent anomaly results <span className="count-chip">{items.length}</span></h2></div>
        </div>
        {status === 'loading' ? (
          <div className="table-loading"><span className="spinner" />Loading anomaly results…</div>
        ) : items.length ? (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Detected</th><th>Flag</th><th>Severity</th><th>Decision score</th><th>Range flags</th><th>Recommended action</th></tr></thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.anomaly_id}>
                    <td>{formatDate(item.detected_at)}</td>
                    <td><span className={`status-pill ${item.is_anomaly ? 'status-critical' : 'status-healthy'}`}>{item.is_anomaly ? 'ANOMALOUS' : 'NORMAL'}</span></td>
                    <td>{item.severity}</td>
                    <td>{Number(item.anomaly_score).toFixed(4)}</td>
                    <td>{Array.isArray(item.range_flags) && item.range_flags.length ? item.range_flags.join(', ') : 'None'}</td>
                    <td>{item.recommended_action}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : status === 'ready' ? (
          <EmptyState title="No anomaly results recorded" icon="AN">
            Submit a sensor reading or start labeled simulation to generate an Isolation Forest result.
          </EmptyState>
        ) : null}
      </section>
    </>
  )
}
