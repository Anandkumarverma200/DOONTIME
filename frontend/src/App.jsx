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
  const { user, checkingSession } = useAuth()
  if (checkingSession) {
    return <div className="auth-loading"><span className="spinner" />Verifying session…</div>
  }
  if (!user) return <Navigate to="/login" replace />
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
  const { user, checkingSession } = useAuth()
  return (
    <BrowserRouter>
      <Routes>
        <Route
          path="/login"
          element={checkingSession ? <div className="auth-loading"><span className="spinner" />Verifying session…</div> : user ? <Navigate to="/" replace /> : <Suspense fallback={<RouteLoading />}><LoginPage /></Suspense>}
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
