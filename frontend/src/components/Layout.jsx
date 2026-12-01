import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  Award, Activity, Bell, BriefcaseBusiness, CalendarDays, Camera, ChevronLeft, ClipboardCheck, Clock3, FileBarChart,
  KeyRound, LayoutDashboard, LogIn, LogOut, LogOut as LogOutIcon, Menu, Monitor, Moon, Settings, ShieldCheck, Sun, Users, X,
  ShieldOff, Fingerprint,
} from 'lucide-react'
import { useAuthStore } from '../store/authStore'
import { useQuery } from '@tanstack/react-query'
import { adminApi } from '../api/client'

const navigation = [
  ['/', 'Dashboard', LayoutDashboard],
  ['/employees', 'Employees', Users],
  ['/certificates', 'Certificates', Award],
  ['/attendance', 'Attendance', ClipboardCheck],
  ['/kiosk', 'Kiosk', Monitor],
  ['/shifts', 'Shifts & holidays', CalendarDays],
  ['/leave', 'Leave management', Clock3],
  ['/reports', 'Reports', FileBarChart],
  ['/devices', 'Devices', Activity],
  ['/notifications', 'Notifications', Bell],
  ['/audit', 'Audit logs', ShieldCheck],
  ['/settings', 'Settings', Settings],
  ['/enrollment/consents', 'Enrollment consents', ShieldOff],
  ['/enrollment/templates', 'Face templates', Fingerprint],
  ['/admin/departments', 'Departments', BriefcaseBusiness],
  ['/admin/users', 'User Management', Users],
  ['/admin/sessions', 'Sessions', ShieldCheck],
  ['/admin/face-registration', 'Face Registration', Camera],
  ['/admin/check-in', 'Attendance Check-in', LogIn],
  ['/admin/check-out', 'Attendance Check-out', LogOutIcon],
  ['/admin/attendance', 'Attendance Records', ClipboardCheck],
  ['/admin/positions', 'Positions', BriefcaseBusiness],
  ['/admin/roles', 'Roles', ShieldCheck],
  ['/admin/permissions', 'Permissions', KeyRound],
]

export default function Layout({ theme, setTheme }) {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const { user, logout } = useAuthStore()
  const location = useLocation()
  const { data: unread } = useQuery({ queryKey: ['notifications', 'unread'], queryFn: adminApi.unreadCount, refetchInterval: 30000 })
  const title = navigation.find(([path]) => path !== '/' && location.pathname.startsWith(path))?.[1] || 'Dashboard'
  const allowed = (label) => {
    if (user?.is_superuser || label === 'Dashboard' || label === 'Kiosk') return true
    if (['Departments', 'User Management', 'Sessions', 'Positions', 'Roles', 'Permissions', 'Face Registration', 'Attendance Check-in', 'Attendance Check-out', 'Attendance Records', 'Enrollment consents', 'Face templates'].includes(label)) return false
    const map = { Employees: 'employee:read', 'Face enrollment': 'face:enroll', Attendance: 'attendance:read', 'Shifts & holidays': 'shift:read', 'Leave management': 'leave:request', Reports: 'report:read', Devices: 'device:manage', Notifications: true, 'Audit logs': 'audit:read', Settings: 'settings:read', Departments: 'employee:read', Positions: 'employee:read', Roles: true, Permissions: true, Certificates: 'employee:read' }
    return map[label] === true || user?.permissions?.includes(map[label])
  }
  return <div className={`app-shell ${collapsed ? 'sidebar-collapsed' : ''}`}>
    <aside className={`sidebar ${mobileOpen ? 'mobile-open' : ''}`}>
      <div className="brand"><div className="brand-mark">M</div><span>M-attendance</span><button className="mobile-close icon-btn" onClick={() => setMobileOpen(false)}><X size={18} /></button></div>
      <div className="workspace-label">WORKSPACE</div>
      <nav>{navigation.filter(([, label]) => allowed(label)).map(([path, label, Icon]) => <NavLink key={path} to={path} end={path === '/'} onClick={() => setMobileOpen(false)} className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}><Icon size={18} /><span>{label}</span>{label === 'Notifications' && unread?.unread_count > 0 && <b className="notification-dot">{unread.unread_count}</b>}</NavLink>)}</nav>
      <div className="sidebar-bottom"><button className="nav-item" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}><span className="theme-icon">{theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}</span><span>{theme === 'dark' ? 'Light mode' : 'Dark mode'}</span></button><button className="nav-item logout" onClick={logout}><LogOut size={18} /><span>Sign out</span></button></div>
    </aside>
    <div className="main-shell">
      <header className="topbar"><button className="mobile-menu icon-btn" onClick={() => setMobileOpen(true)}><Menu size={20} /></button><button className="collapse-btn icon-btn" onClick={() => setCollapsed(!collapsed)}>{collapsed ? <Menu size={19} /> : <ChevronLeft size={19} />}</button><div className="breadcrumb"><span>Workspace</span><b>/</b><strong>{title}</strong></div><div className="topbar-actions"><div className="connection"><i /> API connected</div><NavLink className="notification-button" to="/notifications"><Bell size={19} />{unread?.unread_count > 0 && <b>{unread.unread_count}</b>}</NavLink><div className="avatar">{(user?.username || 'A').slice(0, 1).toUpperCase()}</div><div className="user-meta"><strong>{user?.username}</strong><span>{user?.is_superuser ? 'Administrator' : 'Workspace member'}</span></div></div></header>
      <main className="content"><Outlet /></main>
    </div>
  </div>
}
