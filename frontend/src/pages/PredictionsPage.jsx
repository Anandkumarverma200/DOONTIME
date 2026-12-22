import { useEffect, useState } from 'react'
import PageHeader from '../components/PageHeader'
import { EmptyState, NoticeState } from '../components/NoticeState'
import { api } from '../services/api'

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString()
}

export default function PredictionsPage() {
  const [items, setItems] = useState([])
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    api.predictions(null, 100)
      .then((response) => {
        if (!Array.isArray(response.items)) throw new Error('The API returned an invalid prediction list.')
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

  function refreshPredictions() {
    setStatus('loading')
    setError('')
    setRefreshKey((key) => key + 1)
  }

  return (
    <>
      <PageHeader
        eyebrow="MODEL OUTPUT"
        title="AI failure prediction"
        description="Calibration-aware benchmark scores derived from stored sensor readings."
        actions={<button className="button button-secondary" type="button" onClick={refreshPredictions} disabled={status === 'loading'}>↻ Refresh</button>}
      />
      <NoticeState title="Synthetic benchmark model score" tone="neutral">
        These values are sigmoid-calibrated AI4I benchmark estimates, not guaranteed real-world failure probabilities.
      </NoticeState>
      {error && <NoticeState title="Predictions could not be loaded" tone="error">{error}</NoticeState>}
      <section className="panel table-panel">
        <div className="panel-heading">
          <div><p className="eyebrow">PREDICTION HISTORY</p><h2>Recent model results <span className="count-chip">{items.length}</span></h2></div>
        </div>
        {status === 'loading' ? (
          <div className="table-loading"><span className="spinner" />Loading predictions…</div>
        ) : items.length ? (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Created</th><th>Risk score</th><th>Risk category</th><th>Model</th><th>Reading</th></tr></thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.prediction_id}>
                    <td>{formatDate(item.created_at)}</td>
                    <td><strong>{(Number(item.risk_score) * 100).toFixed(1)}%</strong></td>
                    <td><span className={`status-pill status-${item.risk_category?.toLowerCase()}`}>{item.risk_category}</span></td>
                    <td>{item.model_version}</td>
                    <td>{item.reading_id}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : status === 'ready' ? (
          <EmptyState title="No predictions recorded" icon="AI">
            Submit a sensor reading or start labeled simulation. It will be analyzed and stored automatically.
          </EmptyState>
        ) : null}
      </section>
    </>
  )
}
