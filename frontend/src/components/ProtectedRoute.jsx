import { Navigate, useLocation } from 'react-router-dom'
import { useAuthStore } from '../store/authStore'

export function ProtectedRoute({ children }) {
  const location = useLocation()
  const { user, loading, initialized } = useAuthStore()
  if (!initialized || loading) return <div className="screen-loader"><span className="spinner" /> Loading workspace…</div>
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return children
}

export function PermissionGate({ permission, children, fallback = null }) {
  const user = useAuthStore((state) => state.user)
  if (!permission || user?.is_superuser || user?.permissions?.includes(permission)) return children
  return fallback
}
