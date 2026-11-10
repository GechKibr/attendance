import { useEffect, useState } from 'react'
import { Bell, CalendarDays, Check, ChevronDown, ClipboardCheck, KeyRound, LayoutDashboard, LogOut, Menu, ShieldCheck, Users, X } from 'lucide-react'
import api from './api'
import OverviewPage from './pages/OverviewPage'
import EmployeesPage from './pages/EmployeesPage'
import AttendancePage from './pages/AttendancePage'
import EmployeeModal from './pages/EmployeeModal'
import LoginPage from './pages/LoginPage'
import MyAttendancePage from './pages/MyAttendancePage'
import Phase2Page from './pages/Phase2Page'
import AccessControlPage from './pages/AccessControlPage'
import './App.css'

const today = () => new Date().toISOString().slice(0, 10)

export default function App() {
  const [view, setView] = useState('overview')
  const [user, setUser] = useState(null)
  const [employees, setEmployees] = useState([])
  const [attendance, setAttendance] = useState({ records: [], absent_employee_ids: [] })
  const [date, setDate] = useState(today())
  const [query, setQuery] = useState('')
  const [modal, setModal] = useState(null)
  const [notice, setNotice] = useState(null)
  const [loading, setLoading] = useState(true)

  const showError = (error) => setNotice({ type: 'error', text: error.response?.data?.detail || error.message || 'Something went wrong.' })
  const userRole = getRole(user)
  const isStaff = user && userRole !== 'employee'
  const loadEmployees = async () => {
    if (!isStaff) return
    const { data } = await api.get('/api/employees?include_inactive=true')
    setEmployees(data)
  }
  const loadAttendance = async (selectedDate = date) => {
    const { data } = await api.get('/api/attendance', { params: { day: selectedDate } })
    setAttendance(data)
  }

  useEffect(() => {
    if (!localStorage.getItem('attendance_token')) {
      setLoading(false)
      return
    }
    api.get('/api/me')
      .then(({ data }) => { setUser(data); if (getRole(data) === 'employee') setView('attendance') })
      .catch(() => localStorage.removeItem('attendance_token'))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    if (!user || !isStaff) return
    Promise.all([loadEmployees(), loadAttendance()]).catch(showError)
  // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [user])

  useEffect(() => {
    if (user && isStaff && view === 'attendance') loadAttendance().catch(showError)
  // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [date, view, user])

  const notify = (text) => {
    setNotice({ type: 'success', text })
    window.setTimeout(() => setNotice(null), 4500)
  }

  const saveEmployee = async (form, photos, id) => {
    const data = new FormData()
    Object.entries(form).forEach(([key, value]) => data.append(key, value))
    photos.forEach((photo, index) => data.append('photos', photo, `photo_${index + 1}.jpg`))
    if (id) {
      await api.put(`/api/employees/${id}`, form)
      if (photos.length) await api.post(`/api/employees/${id}/faces`, data)
      notify('Employee details updated.')
    } else {
      await api.post('/api/employees', data)
      notify('Employee enrolled successfully.')
    }
    setModal(null)
    await loadEmployees()
  }

  const deactivate = async (employee) => {
    if (!window.confirm(`Deactivate ${employee.full_name}?`)) return
    try {
      await api.delete(`/api/employees/${employee.id}`)
      notify('Employee deactivated.')
      await loadEmployees()
    } catch (error) {
      showError(error)
    }
  }

  const logout = async () => {
    try { await api.post('/api/auth/logout') } catch { /* the local session still needs clearing */ }
    localStorage.removeItem('attendance_token')
    setUser(null)
    setView('overview')
  }

  if (loading) return <div className="loading">Loading workspace...</div>
  if (!user) return <LoginPage onLogin={(nextUser) => { setUser(nextUser); setView(getRole(nextUser) === 'employee' ? 'attendance' : 'overview'); setLoading(false) }} />

  const activeEmployees = employees.filter((employee) => employee.active)
  const visibleEmployees = employees.filter((employee) => `${employee.full_name} ${employee.employee_code} ${employee.department}`.toLowerCase().includes(query.toLowerCase()))
  const pageTitle = view === 'overview' ? 'Overview' : view === 'employees' ? 'Employees' : view === 'attendance' ? (userRole === 'employee' ? 'My attendance' : 'Attendance') : view === 'access-control' ? 'Roles & permissions' : 'Rules and approvals'
  const navigation = userRole === 'employee'
    ? [{ icon: <CalendarDays size={18} />, label: 'My attendance', value: 'attendance' }]
    : [
        { icon: <LayoutDashboard size={18} />, label: 'Overview', value: 'overview' },
        { icon: <Users size={18} />, label: 'Employees', value: 'employees', badge: activeEmployees.length },
        { icon: <CalendarDays size={18} />, label: 'Attendance', value: 'attendance' },
        { icon: <ClipboardCheck size={18} />, label: userRole === 'hr_admin' ? 'Rules & approvals' : 'Corrections', value: 'rules' },
        ...(userRole === 'admin' ? [{ icon: <KeyRound size={18} />, label: 'Roles & permissions', value: 'access-control' }] : []),
      ]

  return <div className="shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><ShieldCheck size={21} /></div><span>Attend<span className="brand-accent">ly</span></span></div>
      <div className="workspace-label">WORKSPACE</div>
      <nav>{navigation.map((item) => <NavItem key={item.value} icon={item.icon} label={item.label} active={view === item.value} onClick={() => setView(item.value)} badge={item.badge} />)}</nav>
      <div className="sidebar-bottom">
        <button className="nav-item" onClick={logout}><LogOut size={18} /><span>Sign out</span></button>
        <div className="profile"><div className="avatar">{initials(user)}</div><div><strong>{user.username}</strong><small>{roleLabel(userRole)}</small></div><ChevronDown size={15} /></div>
      </div>
    </aside>
    <main className="content">
      <header className="topbar"><button className="mobile-menu"><Menu size={20} /></button><div className="breadcrumb">Workspace <span>/</span> <b>{pageTitle}</b></div><div className="top-actions"><button className="icon-button"><Bell size={18} /></button><div className="mini-avatar">{initials(user)}</div></div></header>
      {notice && <div className={`toast ${notice.type}`}><Check size={17} />{notice.text}<button onClick={() => setNotice(null)}><X size={15} /></button></div>}
      {view === 'overview' && <OverviewPage employees={employees} attendance={attendance} onNavigate={setView} />}
      {view === 'employees' && <EmployeesPage employees={visibleEmployees} query={query} setQuery={setQuery} onAdd={() => setModal({ type: 'create' })} onEdit={(employee) => setModal({ type: 'edit', employee })} onDeactivate={deactivate} />}
      {view === 'attendance' && (userRole === 'employee' ? <MyAttendancePage onNotify={notify} onError={showError} /> : <AttendancePage employees={employees} attendance={attendance} date={date} setDate={setDate} onRefresh={() => loadAttendance()} onResult={notify} onError={showError} />)}
      {view === 'rules' && <Phase2Page user={user} employees={employees} onNotify={notify} onError={showError} />}
      {view === 'access-control' && userRole === 'admin' && <AccessControlPage onNotify={notify} onError={showError} />}
    </main>
    {modal && <EmployeeModal modal={modal} onClose={() => setModal(null)} onSave={saveEmployee} />}
  </div>
}

function NavItem({ icon, label, active, onClick, badge }) {
  return <button className={`nav-item ${active ? 'active' : ''}`} onClick={onClick}>{icon}<span>{label}</span>{badge !== undefined && <em>{badge}</em>}</button>
}

function initials(user) {
  return user.username?.slice(0, 2).toUpperCase() || 'U'
}

function roleLabel(role) {
  return role === 'admin' ? 'Administrator' : role === 'hr_admin' ? 'HR administrator' : role === 'manager' ? 'Manager' : 'Employee'
}

function getRole(user) {
  if (!user) return null
  const roles = user.roles?.map((role) => role.name) || []
  return roles.includes('admin') ? 'admin' : roles.includes('hr_admin') ? 'hr_admin' : roles.includes('manager') ? 'manager' : roles[0] || user.role
}
