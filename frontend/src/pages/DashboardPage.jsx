import { useQuery } from '@tanstack/react-query'
import { Activity, CalendarCheck, ClockAlert, UserCheck, UsersRound } from 'lucide-react'
import { attendanceApi, adminApi, employeesApi } from '../api/client'
import { Card, EmptyState, ErrorState, PageHeader, StatCard, StatusBadge } from '../components/ui'
import { useAuthStore } from '../store/authStore'

const today = new Date().toISOString().slice(0, 10)
const todayLabel = new Date().toLocaleDateString(undefined, { weekday: 'long', month: 'short', day: 'numeric' })

function fmtTime(iso) {
  if (!iso) return null
  return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

export default function DashboardPage() {
  const user = useAuthStore((s) => s.user)
  const employees = useQuery({ queryKey: ['employees'], queryFn: () => employeesApi.list() })
  const summary = useQuery({
    queryKey: ['attendance-summary', today],
    queryFn: () => attendanceApi.dailySummary({ work_date: today }),
  })
  const records = useQuery({
    queryKey: ['attendance', today],
    queryFn: () => attendanceApi.records({ start_date: today, end_date: today, size: 8 }),
  })
  const notifications = useQuery({
    queryKey: ['notifications', 'recent'],
    queryFn: () => adminApi.notifications({ size: 5 }),
  })

  if (employees.isError || summary.isError) {
    return (
      <ErrorState
        error={employees.error || summary.error}
        onRetry={() => { employees.refetch(); summary.refetch() }}
      />
    )
  }

  const total = employees.data?.length || 0
  const data = summary.data || {}
  // /reports/daily/summary returns AttendanceSummaryOut: counts live in by_status.
  // Fall back to the flat dict for older responses.
  const byStatus = data.by_status || data
  const count = (key) => Number(byStatus[key] ?? 0)

  const present = count('on_time') + count('late')
  const attendanceRate = total ? Math.round((present / total) * 100) : 0

  return (
    <div>
      <PageHeader
        eyebrow="OVERVIEW"
        title={`Good morning, ${user?.username || 'there'}.`}
        description="Here is what is happening across your organization today."
        action={<div className="date-pill"><CalendarCheck size={16} />{todayLabel}</div>}
      />

      <div className="stats-grid">
        <StatCard label="Active employees" value={total} note="Current workforce" icon={UsersRound} />
        <StatCard
          label="Present today"
          value={present}
          note={`${count('late')} late arrival${count('late') !== 1 ? 's' : ''}`}
          icon={UserCheck}
          tone="green"
        />
        <StatCard
          label="Absent"
          value={count('absent')}
          note="Needs attention"
          icon={ClockAlert}
          tone="amber"
        />
        <StatCard
          label="Attendance rate"
          value={total ? `${attendanceRate}%` : '—'}
          note="Based on today's records"
          icon={Activity}
          tone="violet"
        />
      </div>

      <div className="dashboard-grid">
        <Card>
          <div className="card-heading">
            <div>
              <h2>Today's attendance</h2>
              <p className="muted">Latest records from the organization</p>
            </div>
            <a href="/attendance" className="text-link">View all →</a>
          </div>
          {records.isLoading ? (
            <div className="table-loading" />
          ) : records.data?.length ? (
            <div className="mini-list">
              {records.data.map((record) => (
                <div className="mini-row" key={record.id}>
                  <div className="avatar soft">
                    {record.employee?.full_name?.slice(0, 1) || 'E'}
                  </div>
                  <div className="mini-main">
                    <strong>
                      {record.employee?.full_name || `Employee #${record.employee_id}`}
                    </strong>
                    <span>
                      {fmtTime(record.check_in) || 'No check-in'}
                      {record.check_out ? ` · ${fmtTime(record.check_out)}` : ''}
                      {record.session_type ? ` · ${record.session_type}` : ''}
                    </span>
                  </div>
                  <StatusBadge value={record.status} />
                </div>
              ))}
            </div>
          ) : (
            <EmptyState
              title="No attendance records"
              description="Records will appear when your team checks in."
            />
          )}
        </Card>

        <Card>
          <div className="card-heading">
            <div>
              <h2>Recent notifications</h2>
              <p className="muted">Stay on top of approvals and alerts</p>
            </div>
            <a href="/notifications" className="text-link">See all →</a>
          </div>
          {notifications.data?.length ? (
            <div className="notification-list">
              {notifications.data.map((n) => (
                <div className="notification-item" key={n.id}>
                  <div className="notification-bullet" />
                  <div>
                    <strong>{n.title}</strong>
                    <span>{n.body || n.type}</span>
                    <small>{new Date(n.created_at).toLocaleDateString()}</small>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState title="All caught up" description="There are no recent notifications." />
          )}
        </Card>
      </div>
    </div>
  )
}
