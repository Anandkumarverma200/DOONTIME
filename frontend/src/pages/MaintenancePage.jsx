import { useEffect, useState } from 'react'
import PageHeader from '../components/PageHeader'
import { EmptyState, NoticeState } from '../components/NoticeState'
import { api } from '../services/api'

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString()
}

export default function MaintenancePage() {
  const [items, setItems] = useState([])
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const [updating, setUpdating] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    api.workOrders()
      .then((response) => {
        if (!Array.isArray(response.items)) throw new Error('The API returned an invalid work-order list.')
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

  async function changeStatus(workOrderId, nextStatus) {
    if (updating) return
    setUpdating(workOrderId)
    setError('')
    setSuccessMessage('')
    try {
      await api.updateWorkOrder(workOrderId, nextStatus)
      setSuccessMessage(`Work order ${workOrderId.slice(0, 8)} updated to ${nextStatus.replace('_', ' ')}.`)
      setStatus('loading')
      setRefreshKey((key) => key + 1)
    } catch (updateError) {
      setError(updateError.message)
    } finally {
      setUpdating('')
    }
  }

  function refreshWorkOrders() {
    setStatus('loading')
    setError('')
    setRefreshKey((key) => key + 1)
  }

  return (
    <>
      <PageHeader
        eyebrow="WORK MANAGEMENT"
        title="Maintenance management"
        description="View automated work orders and manage maintenance lifecycle status."
        actions={<button className="button button-secondary" type="button" onClick={refreshWorkOrders} disabled={status === 'loading' || Boolean(updating)}>↻ Refresh</button>}
      />
      {error && <NoticeState title="Work orders could not be loaded or updated" tone="error">{error}</NoticeState>}
      {successMessage && <NoticeState title="Work order updated" tone="success">{successMessage}</NoticeState>}
      <NoticeState title="Automatic creation is active" tone="neutral">
        A work order is created only when a model-estimated risk score meets or exceeds the configured threshold. A machine cannot have duplicate unresolved work orders.
      </NoticeState>
      <section className="panel table-panel">
        <div className="panel-heading">
          <div><p className="eyebrow">MAINTENANCE QUEUE</p><h2>Work orders <span className="count-chip">{items.length}</span></h2></div>
        </div>
        {status === 'loading' ? (
          <div className="table-loading"><span className="spinner" />Loading work orders…</div>
        ) : items.length ? (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Work order</th><th>Machine</th><th>Risk</th><th>Problem</th><th>Recommended action</th><th>Status</th><th>Created</th><th /></tr></thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.work_order_id}>
                    <td><strong>{item.work_order_id.slice(0, 8)}</strong></td>
                    <td>{item.machine_id}</td>
                    <td><strong>{(Number(item.failure_probability) * 100).toFixed(1)}%</strong><br /><span>{item.risk_level}</span></td>
                    <td>{item.problem_description}</td>
                    <td>{item.recommended_action}</td>
                    <td><span className={`status-pill status-${item.status === 'completed' ? 'healthy' : item.status === 'in_progress' ? 'blue' : 'amber'}`}>{item.status.replace('_', ' ')}</span></td>
                    <td>{formatDate(item.created_at)}</td>
                    <td>
                      {item.status === 'pending' && (
                        <button className="table-action" type="button" disabled={Boolean(updating)} onClick={() => changeStatus(item.work_order_id, 'in_progress')}>{updating === item.work_order_id ? 'Updating…' : 'Start'}</button>
                      )}
                      {item.status === 'in_progress' && (
                        <button className="table-action" type="button" disabled={Boolean(updating)} onClick={() => changeStatus(item.work_order_id, 'completed')}>{updating === item.work_order_id ? 'Updating…' : 'Complete'}</button>
                      )}
                      {item.status === 'completed' && <span className="muted">Closed</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : status === 'ready' ? (
          <EmptyState title="No work orders" icon="WO">
            Submit readings that meet or exceed the configured work-order threshold.
          </EmptyState>
        ) : null}
      </section>
    </>
  )
}
