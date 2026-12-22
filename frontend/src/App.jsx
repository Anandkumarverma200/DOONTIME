import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import AppShell from './components/AppShell'
import { AuthProvider } from './context/AuthContext'
import { useAuth } from './hooks/useAuth'
import './App.css'

const AnalyticsPage = lazy(() => import('./pages/AnalyticsPage'))
const AnomaliesPage = lazy(() => import('./pages/AnomaliesPage'))
const DashboardPage = lazy(() => import('./pages/DashboardPage'))
const LoginPage = lazy(() => import('./pages/LoginPage'))
const MachineDetailPage = lazy(() => import('./pages/MachineDetailPage'))
const MachinesPage = lazy(() => import('./pages/MachinesPage'))
const MaintenancePage = lazy(() => import('./pages/MaintenancePage'))
const NotFoundPage = lazy(() => import('./pages/NotFoundPage'))
const PredictionsPage = lazy(() => import('./pages/PredictionsPage'))

function RouteLoading() {
  return <div className="auth-loading"><span className="spinner" />Loading workspace…</div>
}

function ProtectedRoutes() {
  const { user, checkingSession, sessionStatus } = useAuth()
  if (checkingSession) {
    return <div className="auth-loading"><span className="spinner" />Verifying session…</div>
  }
  if (sessionStatus !== 'authenticated' || !user) return <Navigate to="/login" replace />
  return (
    <Suspense fallback={<RouteLoading />}>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<DashboardPage />} />
          <Route path="machines" element={<MachinesPage />} />
          <Route path="machines/:machineId" element={<MachineDetailPage />} />
          <Route path="predictions" element={<PredictionsPage />} />
          <Route path="anomalies" element={<AnomaliesPage />} />
          <Route path="maintenance" element={<MaintenancePage />} />
          <Route path="analytics" element={<AnalyticsPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </Suspense>
  )
}

function AppRoutes() {
  const {
    checkingSession,
    logout,
    retrySessionValidation,
    sessionError,
    sessionStatus,
  } = useAuth()
  if (checkingSession) {
    return <div className="auth-loading"><span className="spinner" />Verifying session…</div>
  }
  if (sessionStatus === 'unavailable') {
    return (
      <main className="auth-loading">
        <section>
          <h1>Service temporarily unavailable</h1>
          <p role="alert">
            {sessionError || 'The service could not validate your session. Your session is saved; retry when the service is available.'}
          </p>
          <button
            className="button button-primary"
            type="button"
            onClick={retrySessionValidation}
          >
            Retry session validation
          </button>
          <button
            className="button button-secondary"
            type="button"
            onClick={logout}
          >
            Sign out
          </button>
        </section>
      </main>
    )
  }
  return (
    <BrowserRouter>
      <Routes>
        <Route
          path="/login"
          element={<Suspense fallback={<RouteLoading />}><LoginPage /></Suspense>}
        />
        <Route path="/*" element={<ProtectedRoutes />} />
      </Routes>
    </BrowserRouter>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <AppRoutes />
    </AuthProvider>
  )
}
