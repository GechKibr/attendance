import { LockKeyhole, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import api from '../api'

export default function LoginPage({ onLogin }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const body = new URLSearchParams({ username, password })
      const { data } = await api.post('/api/auth/login', body, {
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      })
      localStorage.setItem('attendance_token', data.access_token)
      onLogin(data.user)
    } catch (requestError) {
      setError(requestError.response?.data?.detail || 'Unable to sign in. Check your credentials.')
      setBusy(false)
    }
  }

  return <main className="login-shell">
    <section className="login-card">
      <div className="login-brand"><div className="brand-mark"><ShieldCheck size={22} /></div><span>Attend<span className="brand-accent">ly</span></span></div>
      <h1>Welcome back</h1>
      <p className="muted">Sign in to manage attendance and employee records.</p>
      <form onSubmit={submit} className="login-form">
        <label className="field">Username<input value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="username" required /></label>
        <label className="field">Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" required /></label>
        {error && <p className="camera-error form-error">{error}</p>}
        <button className="button primary login-button" disabled={busy}>{busy ? 'Signing in...' : <><LockKeyhole size={16} /> Sign in</>}</button>
      </form>
    </section>
  </main>
}
