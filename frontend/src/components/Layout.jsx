import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  Activity, Award, Bell, BriefcaseBusiness, CalendarDays, Camera,
  ChevronLeft, ClipboardCheck, Clock3, FileBarChart, Fingerprint,
  KeyRound, LayoutDashboard, LogIn, LogOut, Menu, Monitor, Moon,
  Settings, ShieldCheck, ShieldOff, Sun, Users, X,
} from 'lucide-react'
import { LogOut as LogOutIcon } from 'lucide-react'
import { useAuthStore } from '../store/authStore'
import { useQuery } from '@tanstack/react-query'
import { adminApi } from '../api/client'

/* ── Navigation groups ────────────────────────────────────── */
const NAV_GROUPS = [
  {
    label: 'Main',
    items: [
      ['/', 'Dashboard', LayoutDashboard],
    ],
  },
  {
    label: 'Workforce',
    items: [
      ['/employees', 'Employees', Users],
      ['/admin/departments', 'Departments', BriefcaseBusiness],
      ['/admin/positions', 'Positions', BriefcaseBusiness],
      ['/certificates', 'Certificates', Award],
    ],
  },
  {
    label: 'Attendance',
    items: [
      ['/attendance', 'Attendance', ClipboardCheck],
      ['/admin/attendance', 'Attendance Records', ClipboardCheck],
      ['/admin/check-in', 'Attendance Check-in', LogIn],
      ['/admin/check-out', 'Attendance Check-out', LogOutIcon],
      ['/kiosk', 'Kiosk', Monitor],
      ['/shifts', 'Shifts & holidays', CalendarDays],
      ['/leave', 'Leave management', Clock3],
    ],
  },
  {
    label: 'Monitoring & Insights',
    items: [
      ['/reports', 'Reports', FileBarChart],
      ['/devices', 'Devices', Activity],
      ['/notifications', 'Notifications', Bell],
      ['/audit', 'Audit logs', ShieldCheck],
    ],
  },
  {
    label: 'Face Enrollment',
    items: [
      ['/enrollment/consents', 'Enrollment consents', ShieldOff],
      ['/enrollment/templates', 'Face templates', Fingerprint],
      ['/admin/face-registration', 'Face Registration', Camera],
    ],
  },
  {
    label: 'Administration',
    items: [
      ['/admin/users', 'User Management', Users],
      ['/admin/roles', 'Roles', ShieldCheck],
      ['/admin/permissions', 'Permissions', KeyRound],
      ['/admin/sessions', 'Sessions', ShieldCheck],
      ['/settings', 'Settings', Settings],
    ],
  },
]

/* Flat map for breadcrumb lookup */
const ALL_NAV = NAV_GROUPS.flatMap((g) => g.items)

/* Permission map */
const PERMISSION_MAP = {
  Employees: 'employee:read',
  Certificates: 'employee:read',
  Attendance: 'attendance:read',
  'Attendance Records': null,     // superuser only — handled separately
  'Attendance Check-in': null,
  'Attendance Check-out': null,
  Kiosk: true,
  'Shifts & holidays': 'shift:read',
  'Leave management': 'leave:request',
  Reports: 'report:read',
  Devices: 'device:manage',
  Notifications: true,
  'Audit logs': 'audit:read',
  Settings: 'settings:read',
  Departments: null,
  Positions: null,
  'User Management': null,
  Roles: null,
  Permissions: null,
  Sessions: null,
  'Enrollment consents': null,
  'Face templates': null,
  'Face Registration': null,
  Dashboard: true,
}

const SUPERUSER_ONLY = new Set([
  'Departments', 'Positions', 'User Management', 'Roles', 'Permissions',
  'Sessions', 'Enrollment consents', 'Face templates', 'Face Registration',
  'Attendance Records', 'Attendance Check-in', 'Attendance Check-out',
])

export default function Layout({ theme, setTheme }) {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const { user, logout } = useAuthStore()
  const location = useLocation()

  const { data: unread } = useQuery({
    queryKey: ['notifications', 'unread'],
    queryFn: adminApi.unreadCount,
    refetchInterval: 30000,
  })

  /* Determine current page title for breadcrumb */
  const currentItem = ALL_NAV.find(([path]) =>
    path !== '/' && location.pathname.startsWith(path),
  )
  const title = currentItem?.[1] || 'Dashboard'

  /* Permission check */
  function allowed(label) {
    if (user?.is_superuser || label === 'Dashboard' || label === 'Kiosk') return true
    if (SUPERUSER_ONLY.has(label)) return false
    const perm = PERMISSION_MAP[label]
    if (perm === true) return true
    if (perm == null) return false
    return user?.permissions?.includes(perm)
  }

  const initials = (user?.username || 'A').slice(0, 1).toUpperCase()

  return (
    <div className={`app-shell ${collapsed ? 'sidebar-collapsed' : ''}`}>
      {/* Mobile overlay */}
      {mobileOpen && (
        <div className="sidebar-overlay" onClick={() => setMobileOpen(false)} />
      )}

      {/* ── Sidebar ───────────────────────────────────────── */}
      <aside className={`sidebar ${mobileOpen ? 'mobile-open' : ''}`}>
        {/* Brand */}
        <div className="brand">
          <div className="brand-mark">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
              <circle cx="9" cy="7" r="4" />
              <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
              <path d="M16 3.13a4 4 0 0 1 0 7.75" />
            </svg>
          </div>
          <div className="brand-name">
            M-Attendance
            <small>Workspace</small>
          </div>
          <button className="icon-btn mobile-close" onClick={() => setMobileOpen(false)} style={{ marginLeft: 'auto', color: 'rgba(255,255,255,.5)' }}>
            <X size={18} />
          </button>
        </div>

        {/* Navigation */}
        <nav className="sidebar-nav">
          {NAV_GROUPS.map((group) => {
            const visibleItems = group.items.filter(([, label]) => allowed(label))
            if (!visibleItems.length) return null
            return (
              <div className="nav-group" key={group.label}>
                <div className="nav-group-label">{group.label}</div>
                {visibleItems.map(([path, label, Icon]) => (
                  <NavLink
                    key={path}
                    to={path}
                    end={path === '/'}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
                    data-tooltip={label}
                    title={collapsed ? label : undefined}
                  >
                    <Icon size={17} />
                    <span className="nav-label">{label}</span>
                    {label === 'Notifications' && (unread?.unread_count > 0) && (
                      <b className="notification-dot">{unread.unread_count}</b>
                    )}
                  </NavLink>
                ))}
              </div>
            )
          })}
        </nav>

        {/* Sidebar footer */}
        <div className="sidebar-footer">
          {/* User info */}
          <div className="sidebar-user">
            <div className="topbar-avatar" style={{ width: 30, height: 30, fontSize: 12, background: 'rgba(255,255,255,.12)', color: '#fff', border: '1.5px solid rgba(255,255,255,.18)' }}>
              {initials}
            </div>
            <div className="sidebar-user-info">
              <strong>{user?.username}</strong>
              <span>{user?.is_superuser ? 'Administrator' : 'Member'}</span>
            </div>
          </div>

          {/* Theme toggle */}
          <button
            className="nav-item"
            onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
          >
            {theme === 'dark' ? <Sun size={17} /> : <Moon size={17} />}
            <span className="nav-label sidebar-bottom-label">
              {theme === 'dark' ? 'Light mode' : 'Dark mode'}
            </span>
          </button>

          {/* Sign out */}
          <button className="nav-item nav-logout" onClick={logout}>
            <LogOut size={17} />
            <span className="nav-label sidebar-bottom-label">Sign out</span>
          </button>
        </div>
      </aside>

      {/* ── Main content ──────────────────────────────────── */}
      <div className="main-shell">
        {/* Topbar */}
        <header className="topbar">
          <div className="topbar-left">
            {/* Mobile menu */}
            <button
              className="icon-btn mobile-menu"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu size={20} />
            </button>

            {/* Collapse (desktop) */}
            <button
              className="icon-btn collapse-btn"
              onClick={() => setCollapsed(!collapsed)}
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            >
              {collapsed ? <Menu size={19} /> : <ChevronLeft size={19} />}
            </button>

            {/* Breadcrumb */}
            <nav className="breadcrumb" aria-label="Breadcrumb">
              <span>Workspace</span>
              <span className="sep">/</span>
              <strong>{title}</strong>
            </nav>
          </div>

          <div className="topbar-right">
            {/* API status */}
            <div className="topbar-status">
              <span className="dot" />
              Connected
            </div>

            {/* Notifications */}
            <NavLink
              className="notification-button icon-btn"
              to="/notifications"
              aria-label={`Notifications${unread?.unread_count > 0 ? ` (${unread.unread_count} unread)` : ''}`}
            >
              <Bell size={18} />
              {unread?.unread_count > 0 && <b>{unread.unread_count}</b>}
            </NavLink>

            {/* Theme toggle (topbar, mobile-visible) */}
            <button
              className="icon-btn"
              onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
              aria-label="Toggle theme"
              style={{ display: 'none' }}
            />

            {/* User avatar + meta */}
            <div className="topbar-avatar" aria-hidden="true">{initials}</div>
            <div className="topbar-user">
              <strong>{user?.username}</strong>
              <span>{user?.is_superuser ? 'Administrator' : 'Member'}</span>
            </div>
          </div>
        </header>

        {/* Page */}
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
