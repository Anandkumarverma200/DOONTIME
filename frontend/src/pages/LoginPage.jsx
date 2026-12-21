import { useEffect, useState } from 'react'
import { Navigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { api } from '../services/api'
import { NoticeState } from '../components/NoticeState'

function BrandMark() {
  return (
    <div className="brand-mark brand-mark-large" aria-hidden="true">
      <span />
      <span />
      <span />
      <span />
    </div>
  )
}

export default function LoginPage() {
  const { user, login, checkingSession, sessionError } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(sessionError)
  const [submitting, setSubmitting] = useState(false)
  const [apiState, setApiState] = useState('checking')

  useEffect(() => {
    let active = true
    api.health()
      .then(() => { if (active) setApiState('online') })
      .catch((healthError) => {
        if (active) setApiState(healthError.status === 503 ? 'degraded' : 'offline')
      })
    return () => { active = false }
  }, [])

  if (checkingSession) {
    return <div className="auth-loading"><span className="spinner" />Verifying session…</div>
  }
  if (user) return <Navigate to="/" replace />

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await login(email.trim(), password)
    } catch (loginError) {
      setError(loginError.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="login-page">
      <div className="login-decoration login-decoration-one" />
      <div className="login-decoration login-decoration-two" />
      <section className="login-panel">
        <div className="login-brand">
          <BrandMark />
          <div>
            <span className="brand-name">DO<span>0</span>NTIME</span>
            <span className="brand-caption">INDUSTRIAL INTELLIGENCE</span>
          </div>
        </div>
        <div className="login-copy">
          <p className="eyebrow">SECURE OPERATOR ACCESS</p>
          <h1>Welcome back.</h1>
          <p>Sign in to your industrial operations workspace.</p>
        </div>

        {error && <NoticeState title="Sign-in unavailable" tone="error">{error}</NoticeState>}

        <form className="login-form" onSubmit={handleSubmit}>
          <label htmlFor="email">Work email</label>
          <input
            id="email"
            type="email"
            autoComplete="username"
            placeholder="operator@company.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
          />
          <div className="password-label">
            <label htmlFor="password">Password</label>
            <span>Protected by secure sign-in</span>
          </div>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            placeholder="Enter your password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
          />
          <button type="submit" className="button button-primary login-submit" disabled={submitting}>
            {submitting ? <><span className="button-spinner" />Signing in…</> : 'Sign in'}
            {!submitting && <span aria-hidden="true">→</span>}
          </button>
        </form>

        <div className="login-footnote">
          <span className={`connection-dot connection-dot-${apiState}`} />
          {apiState === 'checking'
            ? 'Checking secure API connection'
            : apiState === 'online'
              ? 'API reachable · Authentication required'
              : apiState === 'degraded'
                ? 'API reachable · Database unavailable'
              : 'API unavailable · Check backend configuration'}
        </div>
      </section>
      <aside className="login-aside">
        <div className="login-aside-grid" />
        <div className="login-aside-content">
          <div className="login-aside-tag"><span /> MAINTENANCE INTELLIGENCE</div>
          <h2>Make every machine minute count.</h2>
          <p>One workspace for machine signals, operational context, and maintenance readiness.</p>
          <div className="login-aside-rule" />
          <span className="login-aside-caption">BUILT FOR THE FACTORY FLOOR</span>
        </div>
        <div className="login-aside-footer">
          <span>SECURE ACCESS</span><span>·</span><span>OPERATOR WORKSPACE</span>
        </div>
      </aside>
    </main>
  )
}
