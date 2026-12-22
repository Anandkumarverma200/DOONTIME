import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import { EmptyState, NoticeState } from '../components/NoticeState'
import { api } from '../services/api'

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleDateString()
}

export default function MachinesPage() {
  const [machines, setMachines] = useState([])
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState('')
  const [name, setName] = useState('')
  const [machineId, setMachineId] = useState('')
  const [creating, setCreating] = useState(false)
  const [successMessage, setSuccessMessage] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    api.machines()
      .then((response) => {
        if (!Array.isArray(response.items)) throw new Error('The API returned an invalid machine list.')
        if (active) {
          setMachines(response.items)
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

  async function handleCreate(event) {
    event.preventDefault()
    setError('')
    setSuccessMessage('')
    setCreating(true)
    try {
      await api.createMachine({ machine_id: machineId.trim(), name: name.trim() })
      setMachineId('')
      setName('')
      setSuccessMessage('Machine registered successfully.')
      setStatus('loading')
      setRefreshKey((key) => key + 1)
    } catch (createError) {
      setError(createError.message)
    } finally {
      setCreating(false)
    }
  }

  function refreshMachines() {
    setStatus('loading')
    setError('')
    setRefreshKey((key) => key + 1)
  }

  return (
    <>
      <PageHeader
        eyebrow="EQUIPMENT"
        title="Machine monitoring"
        description="Manage registered machines and inspect their recorded sensor history."
      />
      <NoticeState title="Live sensor streaming is not enabled" tone="neutral">
        Live sensor telemetry is not connected. Open a machine to generate clearly labeled simulated readings or review readings already stored by the API.
      </NoticeState>
      {error && <NoticeState title="Machine operation failed" tone="error">{error}</NoticeState>}
      {successMessage && <NoticeState title="Machine registered" tone="success">{successMessage}</NoticeState>}

      <section className="panel registration-panel">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">EQUIPMENT REGISTRY</p>
            <h2>Register a machine</h2>
          </div>
          <span className="form-note">Machine IDs must be unique</span>
        </div>
        <form className="machine-form" onSubmit={handleCreate}>
          <label>
            <span>Machine ID</span>
            <input
              value={machineId}
              onChange={(event) => setMachineId(event.target.value)}
              maxLength={64}
              pattern="[A-Za-z0-9][A-Za-z0-9._-]{0,63}"
              title="Start with a letter or digit; use only letters, digits, periods, underscores, or hyphens."
              placeholder="e.g. M001"
              required
            />
          </label>
          <label>
            <span>Machine name</span>
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              maxLength={120}
              placeholder="e.g. Main production press"
              required
            />
          </label>
          <button className="button button-primary" type="submit" disabled={creating}>
            {creating ? 'Registering…' : 'Add machine'}
          </button>
        </form>
      </section>

      <section className="panel table-panel">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">REGISTERED EQUIPMENT</p>
            <h2>Machine list <span className="count-chip">{machines.length}</span></h2>
          </div>
          <button className="button button-secondary button-small" type="button" onClick={refreshMachines} disabled={status === 'loading' || creating}>
            ↻ Refresh
          </button>
        </div>
        {status === 'loading' ? (
          <div className="table-loading"><span className="spinner" />Loading machines…</div>
        ) : machines.length ? (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Machine</th><th>Registration date</th><th>Registry status</th><th /></tr></thead>
              <tbody>
                {machines.map((machine) => (
                  <tr key={machine.machine_id}>
                    <td>
                      <span className="machine-cell">
                        <span className="machine-avatar">M</span>
                        <span><strong>{machine.name}</strong><small>{machine.machine_id}</small></span>
                      </span>
                    </td>
                    <td>{formatDate(machine.created_at)}</td>
                    <td><span className="status-pill status-neutral">Registered</span></td>
                    <td><Link className="table-action" to={`/machines/${encodeURIComponent(machine.machine_id)}`}>View readings →</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : status === 'ready' ? (
          <EmptyState title="No machines registered" icon="M">
            Add a machine above. Sensor readings can be submitted through the authenticated API.
          </EmptyState>
        ) : null}
      </section>
    </>
  )
}
