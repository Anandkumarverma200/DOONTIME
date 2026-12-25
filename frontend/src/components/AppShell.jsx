import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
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
import { NoticeState } from './NoticeState'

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
  const { user, logout, logoutError, logoutInProgress } = useAuth()
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const menuButtonRef = useRef(null)
  const firstNavigationLinkRef = useRef(null)
  const menuWasOpenRef = useRef(false)
  const reduceMotion = useReducedMotion()

  useEffect(() => {
    if (!mobileNavOpen) {
      if (menuWasOpenRef.current) menuButtonRef.current?.focus()
      menuWasOpenRef.current = false
      return undefined
    }

    menuWasOpenRef.current = true
    firstNavigationLinkRef.current?.focus()
    function closeOnEscape(event) {
      if (event.key === 'Escape') setMobileNavOpen(false)
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [mobileNavOpen])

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
      <aside id="primary-sidebar" className={`sidebar ${mobileNavOpen ? 'sidebar-open' : ''}`}>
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
              ref={item.to === '/' ? firstNavigationLinkRef : undefined}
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
              <button
                type="button"
                className="logout-button"
                onClick={logout}
                aria-label="Sign out"
                disabled={logoutInProgress}
              >
                <LogOut size={16} aria-hidden="true" />
            </button>
          </div>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <button
            ref={menuButtonRef}
            className="mobile-menu-button"
            type="button"
            aria-label={mobileNavOpen ? 'Close navigation' : 'Open navigation'}
            aria-expanded={mobileNavOpen}
            aria-controls="primary-sidebar"
            onClick={() => setMobileNavOpen((open) => !open)}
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
          {logoutError && (
            <NoticeState
              title="Logout not confirmed"
              tone="error"
              action={
                <button
                  type="button"
                  className="button button-secondary"
                  onClick={logout}
                  disabled={logoutInProgress}
                >
                  Retry server logout
                </button>
              }
            >
              {logoutError}
            </NoticeState>
          )}
          <AnimatePresence mode="wait">
            <motion.div
              key={location.pathname}
              initial={reduceMotion ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={reduceMotion ? { opacity: 1, y: 0 } : { opacity: 0, y: -4 }}
              transition={{ duration: reduceMotion ? 0 : 0.18 }}
            >
              <Outlet />
            </motion.div>
          </AnimatePresence>
          <footer className="app-footer">
            <span>DO0NTIME · Industrial reliability platform</span>
            <span>Simulated readings are labeled · Model scores are estimates</span>
          </footer>
        </main>
      </div>
    </div>
  )
}
