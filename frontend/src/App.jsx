import { useEffect, useState } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { ProtectedRoute } from './components/ProtectedRoute'
import { useAuthStore } from './store/authStore'
import LoginPage from './pages/LoginPage'
import DashboardPage from './pages/DashboardPage'
import EmployeesPage from './pages/EmployeesPage'
import AttendancePage from './pages/AttendancePage'
import KioskPage from './pages/KioskPage'
import OperationsPage from './pages/OperationsPage'
import ReportsPage from './pages/ReportsPage'
import AdminManagementPage from './pages/AdminManagementPage'
import UserManagementPage from './pages/UserManagementPage'
import FaceRegistrationPage from './pages/FaceRegistrationPage'
import AttendanceScanPage from './pages/AttendanceScanPage'
import AttendanceRecordsPage from './pages/AttendanceRecordsPage'
import DevicesPage from './pages/DevicesPage'
import ShiftsHolidaysPage from './pages/ShiftsHolidaysPage'
import LeavePage from './pages/LeavePage'
import CertificatesPage from './pages/CertificatesPage'
import SessionsPage from './pages/SessionsPage'
import EnrollmentConsentPage from './pages/EnrollmentConsentPage'
import EnrollmentTemplatesPage from './pages/EnrollmentTemplatesPage'
import AuditLogsPage from './pages/AuditLogsPage'
import SettingsPage from './pages/SettingsPage'

const queryClient = new QueryClient({ defaultOptions: { queries: { staleTime: 30000, retry: 1 } } })

function Workspace() {
  const [theme, setTheme] = useState(localStorage.getItem('attendance_theme') || 'light')
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('attendance_theme', theme)
  }, [theme])
  return <Layout theme={theme} setTheme={setTheme} />
}

export default function App() {
  const initialize = useAuthStore((state) => state.initialize)
  useEffect(() => { initialize() }, [initialize])
  return <QueryClientProvider client={queryClient}><BrowserRouter><Routes>
    <Route path="/login" element={<LoginPage />} />
    <Route element={<ProtectedRoute><Workspace /></ProtectedRoute>}>
      <Route index element={<DashboardPage />} />
      <Route path="employees" element={<EmployeesPage />} />
      <Route path="certificates" element={<CertificatesPage />} />
      <Route path="attendance" element={<AttendancePage />} />
      <Route path="kiosk" element={<KioskPage />} />
      <Route path="shifts" element={<ShiftsHolidaysPage />} />
      <Route path="leave" element={<LeavePage />} />
      {['notifications'].map((path) => <Route key={path} path={path} element={<OperationsPage kind={`/${path}`} />} />)}
      <Route path="reports" element={<ReportsPage />} />
      <Route path="audit" element={<AuditLogsPage />} />
      <Route path="settings" element={<SettingsPage />} />
      <Route path="devices" element={<DevicesPage />} />
      <Route path="devices/:deviceId" element={<DevicesPage />} />
      <Route path="enrollment" element={<OperationsPage kind="/settings" />} />
      <Route path="enrollment/consents" element={<EnrollmentConsentPage />} />
      <Route path="enrollment/templates" element={<EnrollmentTemplatesPage />} />
      <Route path="admin/sessions" element={<SessionsPage />} />
      <Route path="admin/departments" element={<AdminManagementPage kind="departments" />} />
      <Route path="admin/users" element={<UserManagementPage />} />
      <Route path="admin/face-registration" element={<FaceRegistrationPage />} />
      <Route path="admin/check-in" element={<AttendanceScanPage action="check_in" />} />
      <Route path="admin/check-out" element={<AttendanceScanPage action="check_out" />} />
      <Route path="admin/attendance" element={<AttendanceRecordsPage />} />
      <Route path="admin/positions" element={<AdminManagementPage kind="positions" />} />
      <Route path="admin/roles" element={<AdminManagementPage kind="roles" />} />
      <Route path="admin/permissions" element={<AdminManagementPage kind="permissions" />} />
    </Route>
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></BrowserRouter></QueryClientProvider>
}