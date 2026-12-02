import { Navigate, useLocation } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import { useAuthStore } from '../store/authStore'

export function ProtectedRoute({ children }) {
  const location = useLocation()
  const { user, loading, initialized } = useAuthStore()
  if (!initialized || loading) {
    return (
      <div className="screen-loader">
        <Loader2 size={28} className="spin" />
        <span>Loading workspace…</span>
      </div>
    )
  }
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return children
}

export function PermissionGate({ permission, children, fallback = null }) {
  const user = useAuthStore((state) => state.user)
  if (!permission || user?.is_superuser || user?.permissions?.includes(permission)) return children
  return fallback
}
