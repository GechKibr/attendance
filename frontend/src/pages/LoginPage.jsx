import { useState } from 'react'
import { Eye, EyeOff, LockKeyhole, Users } from 'lucide-react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useAuthStore } from '../store/authStore'
import { getErrorMessage } from '../api/client'
import { Button } from '../components/ui'

export default function LoginPage() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const login = useAuthStore((s) => s.login)
  const navigate = useNavigate()
  const location = useLocation()

  async function submit(e) {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login({ username, password })
      navigate(location.state?.from || '/', { replace: true })
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-page">
      {/* Left — visual panel */}
      <div className="login-visual">
        <div className="login-visual-copy">
          <div className="brand" style={{ padding: 0, marginBottom: 0 }}>
            <div className="brand-mark">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
                <circle cx="9" cy="7" r="4" />
                <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
                <path d="M16 3.13a4 4 0 0 1 0 7.75" />
              </svg>
            </div>
            <span style={{ fontFamily: "'Plus Jakarta Sans', sans-serif", fontWeight: 800, fontSize: 17, color: '#fff' }}>
              M-Attendance
            </span>
          </div>

          <h1>Modern attendance management, simplified.</h1>
          <p>
            Face-recognition check-in, shift scheduling, leave management, and real-time
            reporting — in one unified platform.
          </p>

          <div className="login-stat">
            <strong>99.9%</strong>
            <span>Uptime for attendance operations</span>
          </div>
        </div>
      </div>

      {/* Right — form panel */}
      <div className="login-form-wrap">
        <form className="login-form" onSubmit={submit} noValidate>
          <div>
            <h2>Sign in</h2>
            <p className="login-subtitle">Enter your workspace credentials to continue.</p>
          </div>

          {error && (
            <div className="form-error" role="alert">{error}</div>
          )}

          <label>
            Username
            <div className="input-with-icon">
              <Users size={16} />
              <input
                required
                autoFocus
                autoComplete="username"
                placeholder="Enter your username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
              />
            </div>
          </label>

          <label>
            Password
            <div className="input-with-icon">
              <LockKeyhole size={16} />
              <input
                required
                type={show ? 'text' : 'password'}
                autoComplete="current-password"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <button
                type="button"
                className="input-action"
                onClick={() => setShow(!show)}
                aria-label={show ? 'Hide password' : 'Show password'}
              >
                {show ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </label>

          <Button loading={loading} className="full-width">
            Sign in
          </Button>

          <p className="login-foot">
            Contact your administrator if you need access.
          </p>
        </form>
      </div>
    </div>
  )
}
