import { useQuery } from '@tanstack/react-query'
import {
  Activity, CalendarCheck, ClockAlert, TrendingUp, UserCheck, UsersRound,
} from 'lucide-react'
import { attendanceApi, adminApi, employeesApi } from '../api/client'
import { Card, EmptyState, ErrorState, PageHeader, StatCard, StatusBadge } from '../components/ui'
import { useAuthStore } from '../store/authStore'

const today = new Date().toISOString().slice(0, 10)
const todayLabel = new Date().toLocaleDateString(undefined, {
  weekday: 'long', month: 'long', day: 'numeric',
})

function fmtTime(iso) {
  if (!iso) return null
  return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

export default function DashboardPage() {
  const user = useAuthStore((s) => s.user)

  const employees = useQuery({
    queryKey: ['employees'],
    queryFn: () => employeesApi.list(),
  })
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
  const byStatus = data.by_status || data
  const count = (key) => Number(byStatus[key] ?? 0)

  const present = count('on_time') + count('late')
  const attendanceRate = total ? Math.round((present / total) * 100) : 0

  return (
    <div>
      <PageHeader
        eyebrow="Overview"
        title={`Good morning, ${user?.username || 'there'}.`}
        description="Here is what is happening across your organization today."
        action={
          <div className="date-pill">
            <CalendarCheck size={15} />
            {todayLabel}
          </div>
        }
      />

      {/* KPI stats */}
      <div className="stats-grid">
        <StatCard
          label="Total employees"
          value={employees.isLoading ? '—' : total}
          note="Active workforce"
          icon={UsersRound}
        />
        <StatCard
          label="Present today"
          value={summary.isLoading ? '—' : present}
          note={`${count('late')} late arrival${count('late') !== 1 ? 's' : ''}`}
          icon={UserCheck}
          tone="green"
        />
        <StatCard
          label="Absent"
          value={summary.isLoading ? '—' : count('absent')}
          note="Missing check-in"
          icon={ClockAlert}
          tone="amber"
        />
        <StatCard
          label="Attendance rate"
          value={summary.isLoading ? '—' : (total ? `${attendanceRate}%` : '—')}
          note="Based on today's records"
          icon={total && attendanceRate >= 80 ? TrendingUp : Activity}
          tone={attendanceRate >= 80 ? 'green' : attendanceRate >= 50 ? 'amber' : 'red'}
        />
      </div>

      <div className="dashboard-grid">
        {/* Today's attendance */}
        <Card>
          <div className="card-heading">
            <div>
              <h2>Today's attendance</h2>
              <p>Live records from your organization — {todayLabel}</p>
            </div>
            <a href="/attendance" className="text-link">View all →</a>
          </div>

          {records.isLoading ? (
            <div className="table-loading" />
          ) : records.isError ? (
            <ErrorState error={records.error} onRetry={records.refetch} />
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
                      {record.employee?.employee_code
                        ? `${record.employee.employee_code} · `
                        : ''}
                      {fmtTime(record.check_in) || 'No check-in'}
                      {record.check_out ? ` → ${fmtTime(record.check_out)}` : ''}
                      {record.session_type ? ` · ${record.session_type}` : ''}
                    </span>
                  </div>
                  <StatusBadge value={record.status} />
                </div>
              ))}
            </div>
          ) : (
            <EmptyState
              title="No records yet today"
              description="Attendance entries will appear here as your team checks in."
            />
          )}
        </Card>

        {/* Recent notifications */}
        <Card>
          <div className="card-heading">
            <div>
              <h2>Recent notifications</h2>
              <p>Approvals, alerts, and workspace activity</p>
            </div>
            <a href="/notifications" className="text-link">See all →</a>
          </div>

          {notifications.isLoading ? (
            <div className="table-loading" />
          ) : notifications.isError ? (
            <ErrorState error={notifications.error} onRetry={notifications.refetch} />
          ) : notifications.data?.length ? (
            <div className="notification-list">
              {notifications.data.map((n) => (
                <div className="notification-item" key={n.id}>
                  <div className="notification-bullet" />
                  <div>
                    <strong>{n.title}</strong>
                    <span>{n.body || n.type}</span>
                    <small>
                      {new Date(n.created_at).toLocaleDateString(undefined, {
                        month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
                      })}
                    </small>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState
              title="All caught up"
              description="No recent notifications."
            />
          )}
        </Card>
      </div>
    </div>
  )
}
