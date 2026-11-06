import { useEffect, useState } from 'react'
import { Bell, CalendarDays, Check, ChevronDown, LayoutDashboard, Menu, Settings, ShieldCheck, Users, X } from 'lucide-react'
import api from './api'
import OverviewPage from './pages/OverviewPage'
import EmployeesPage from './pages/EmployeesPage'
import AttendancePage from './pages/AttendancePage'
import EmployeeModal from './pages/EmployeeModal'
import './App.css'

const today = () => new Date().toISOString().slice(0, 10)

export default function App() {
  const [view, setView] = useState('overview')
  const [employees, setEmployees] = useState([])
  const [attendance, setAttendance] = useState({ records: [], absent_employee_ids: [] })
  const [date, setDate] = useState(today())
  const [query, setQuery] = useState('')
  const [modal, setModal] = useState(null)
  const [notice, setNotice] = useState(null)
  const [loading, setLoading] = useState(true)

  const showError = (error) => setNotice({ type: 'error', text: error.response?.data?.detail || error.message || 'Something went wrong.' })
  const loadEmployees = async () => { const { data } = await api.get('/api/employees?include_inactive=true'); setEmployees(data) }
  const loadAttendance = async (selectedDate = date) => { const { data } = await api.get('/api/attendance', { params: { day: selectedDate } }); setAttendance(data) }
  // oxlint-disable-next-line react(set-state-in-effect)
  useEffect(() => { Promise.all([loadEmployees(), loadAttendance()]).catch(showError).finally(() => setLoading(false)) }, [])
  // oxlint-disable-next-line react(set-state-in-effect)
  useEffect(() => { if (view === 'attendance') loadAttendance().catch(showError) }, [date, view])

  const notify = (text) => { setNotice({ type: 'success', text }); window.setTimeout(() => setNotice(null), 4500) }
  const saveEmployee = async (form, photos, id) => {
    const data = new FormData(); Object.entries(form).forEach(([key, value]) => data.append(key, value)); photos.forEach((photo, index) => data.append('photos', photo, `photo_${index + 1}.jpg`))
    if (id) { await api.put(`/api/employees/${id}`, form); if (photos.length) await api.post(`/api/employees/${id}/faces`, data); notify('Employee details updated.') } else { await api.post('/api/employees', data); notify('Employee enrolled successfully.') }
    setModal(null); await loadEmployees()
  }
  const deactivate = async (employee) => { if (!window.confirm(`Deactivate ${employee.full_name}?`)) return; try { await api.delete(`/api/employees/${employee.id}`); notify('Employee deactivated.'); await loadEmployees() } catch (error) { showError(error) } }
  const activeEmployees = employees.filter((employee) => employee.active)
  const visibleEmployees = employees.filter((employee) => `${employee.full_name} ${employee.employee_code} ${employee.department}`.toLowerCase().includes(query.toLowerCase()))
  const pageTitle = view === 'overview' ? 'Overview' : view === 'employees' ? 'Employees' : 'Attendance'

  return <div className="shell"><aside className="sidebar"><div className="brand"><div className="brand-mark"><ShieldCheck size={21} /></div><span>Attend<span className="brand-accent">ly</span></span></div><div className="workspace-label">WORKSPACE</div><nav><NavItem icon={<LayoutDashboard size={18} />} label="Overview" active={view === 'overview'} onClick={() => setView('overview')} /><NavItem icon={<Users size={18} />} label="Employees" active={view === 'employees'} onClick={() => setView('employees')} badge={activeEmployees.length} /><NavItem icon={<CalendarDays size={18} />} label="Attendance" active={view === 'attendance'} onClick={() => setView('attendance')} /></nav><div className="sidebar-bottom"><NavItem icon={<Settings size={18} />} label="Settings" /><div className="profile"><div className="avatar">AD</div><div><strong>Admin account</strong><small>Administrator</small></div><ChevronDown size={15} /></div></div></aside>
    <main className="content"><header className="topbar"><button className="mobile-menu"><Menu size={20} /></button><div className="breadcrumb">Workspace <span>/</span> <b>{pageTitle}</b></div><div className="top-actions"><button className="icon-button"><Bell size={18} /></button><div className="mini-avatar">AD</div></div></header>{notice && <div className={`toast ${notice.type}`}><Check size={17} />{notice.text}<button onClick={() => setNotice(null)}><X size={15} /></button></div>}
      {loading ? <div className="loading">Loading workspace...</div> : view === 'overview' ? <OverviewPage employees={employees} attendance={attendance} onNavigate={setView} /> : view === 'employees' ? <EmployeesPage employees={visibleEmployees} query={query} setQuery={setQuery} onAdd={() => setModal({ type: 'create' })} onEdit={(employee) => setModal({ type: 'edit', employee })} onDeactivate={deactivate} /> : <AttendancePage employees={employees} attendance={attendance} date={date} setDate={setDate} onRefresh={() => loadAttendance()} onResult={notify} onError={showError} />}
    </main>{modal && <EmployeeModal modal={modal} onClose={() => setModal(null)} onSave={saveEmployee} />}
  </div>
}

function NavItem({ icon, label, active, onClick, badge }) {
  return <button className={`nav-item ${active ? 'active' : ''}`} onClick={onClick}>{icon}<span>{label}</span>{badge !== undefined && <em>{badge}</em>}</button>
}
