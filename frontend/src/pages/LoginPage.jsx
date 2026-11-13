import { useState } from 'react'
import { Eye, EyeOff, LockKeyhole, UserRound } from 'lucide-react'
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
    e.preventDefault(); setError(''); setLoading(true)
    try { await login({ username, password }); navigate(location.state?.from || '/', { replace: true }) } catch (err) { setError(getErrorMessage(err)) } finally { setLoading(false) }
  }
  return <div className="login-page"><div className="login-visual"><div className="login-orbit orbit-one" /><div className="login-orbit orbit-two" /><div className="login-visual-copy"><div className="brand"><div className="brand-mark">M</div><span>M-attendance</span></div><h1>Attendance that moves with your people.</h1><p>One calm workspace for face enrollment, daily presence, and decisions that keep your organization moving.</p><div className="login-stat"><strong>01</strong><span>Secure, permission-aware operations</span></div></div></div><div className="login-form-wrap"><form className="login-form" onSubmit={submit}><p className="eyebrow">WELCOME BACK</p><h2>Sign in to your workspace</h2><p className="muted">Use your organization account to continue.</p>{error && <div className="form-error">{error}</div>}<label>Username<div className="input-with-icon"><UserRound size={17} /><input required value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" placeholder="you@organization" /></div></label><label>Password<div className="input-with-icon"><LockKeyhole size={17} /><input required type={show ? 'text' : 'password'} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" placeholder="Enter your password" /><button type="button" className="input-action" onClick={() => setShow(!show)}>{show ? <EyeOff size={17} /> : <Eye size={17} />}</button></div></label><Button loading={loading} className="full-width">Sign in</Button><p className="login-foot">Protected by your organization's session policy.</p></form></div></div>
}
