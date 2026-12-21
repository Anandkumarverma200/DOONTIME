import { useEffect, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import {
  Activity,
  BarChart3,
  BrainCircuit,
  ClipboardList,
  Factory,
  LayoutDashboard,
  LogOut,
  Menu,
  X,
} from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { api } from '../services/api'

const navigation = [
  { to: '/', label: 'Dashboard', Icon: LayoutDashboard, end: true },
  { to: '/machines', label: 'Machine monitoring', Icon: Factory },
  { to: '/predictions', label: 'Failure prediction', Icon: BrainCircuit },
  { to: '/anomalies', label: 'Anomaly detection', Icon: Activity },
  { to: '/maintenance', label: 'Maintenance', Icon: ClipboardList },
  { to: '/analytics', label: 'Analytics & reports', Icon: BarChart3 },
]

function ConnectionBadge() {
  const [apiState, setApiState] = useState({ status: 'checking', label: 'Checking API' })

  useEffect(() => {
    let active = true
    async function checkApi() {
      try {
        const health = await api.health()
        if (!active) return
        setApiState({
          status: health.database === 'connected' ? 'connected' : 'warning',
          label: health.database === 'connected' ? 'API connected' : 'Database unavailable',
        })
      } catch (error) {
        if (active) {
          setApiState(
            error.status === 503
              ? { status: 'warning', label: 'Database unavailable' }
              : { status: 'offline', label: 'API unavailable' },
          )
        }
      }
    }

    checkApi()
    const intervalId = window.setInterval(checkApi, 30_000)
    return () => {
      active = false
      window.clearInterval(intervalId)
    }
  }, [])

  return (
    <span className={`connection-badge connection-${apiState.status}`}>
      <span className="connection-dot" />
      {apiState.label}
    </span>
  )
}

export default function AppShell() {
  const { user, logout } = useAuth()
  const [mobileNavOpen, setMobileNavOpen] = useState(false)

  return (
    <div className="app-shell">
      {mobileNavOpen && (
        <button
          className="mobile-scrim"
          type="button"
          aria-label="Close navigation"
          onClick={() => setMobileNavOpen(false)}
        />
      )}
      <aside className={`sidebar ${mobileNavOpen ? 'sidebar-open' : ''}`}>
        <div className="brand-lockup">
          <div className="brand-mark" aria-hidden="true">
            <span />
            <span />
            <span />
            <span />
          </div>
          <div>
            <span className="brand-name">DO<span>0</span>NTIME</span>
            <span className="brand-caption">INDUSTRIAL INTELLIGENCE</span>
          </div>
        </div>

        <div className="workspace-label">WORKSPACE</div>
        <nav className="primary-nav" aria-label="Primary navigation">
          {navigation.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `nav-link ${isActive ? 'nav-link-active' : ''}`}
              onClick={() => setMobileNavOpen(false)}
            >
              <item.Icon size={18} strokeWidth={1.8} aria-hidden="true" />
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="environment-card">
            <span className="environment-icon"><Activity size={17} /></span>
            <span>
              <strong>Data source aware</strong>
              <small>Readings are labeled</small>
            </span>
          </div>
          <div className="user-card">
            <div className="avatar">{user?.email?.slice(0, 1).toUpperCase() || 'U'}</div>
            <div className="user-copy">
              <strong>{user?.email || 'Operator'}</strong>
              <small>{user?.role || 'Authenticated user'}</small>
            </div>
            <button type="button" className="logout-button" onClick={logout} title="Sign out">
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <button
            className="mobile-menu-button"
            type="button"
            aria-label="Open navigation"
            onClick={() => setMobileNavOpen(true)}
          >
            {mobileNavOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
          <div className="topbar-context">
            <span className="topbar-kicker">OPERATIONS CENTER</span>
            <span className="topbar-divider">/</span>
            <span className="topbar-current">Predictive maintenance</span>
          </div>
          <div className="topbar-right">
            <span className="simulation-label">
              <span className="simulation-dot" />
              Simulation-ready
            </span>
            <ConnectionBadge />
          </div>
        </header>

        <main className="main-content">
          <AnimatePresence mode="wait">
            <motion.div
              key={location.pathname}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.18 }}
            >
              <Outlet />
            </motion.div>
          </AnimatePresence>
          <footer className="app-footer">
            <span>DO0NTIME · Industrial reliability platform</span>
            <span>Operational data only · No synthetic metrics displayed</span>
          </footer>
        </main>
      </div>
    </div>
  )
}
