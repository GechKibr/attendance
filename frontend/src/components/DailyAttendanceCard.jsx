/**
 * DailyAttendanceCard — per-employee two-session daily view.
 * Shows morning + afternoon sessions side-by-side, plus totals.
 */
import { useQuery } from '@tanstack/react-query'
import { attendanceApi } from '../api/client'
import SessionCard from './SessionCard'
import { StatusBadge } from './ui'

function fmtMins(mins) {
  if (!mins) return '0m'
  const h = Math.floor(mins / 60)
  const m = mins % 60
  return h > 0 ? `${h}h ${m}m` : `${m}m`
}

export default function DailyAttendanceCard({ employeeId, workDate, currentSession }) {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['daily-session', employeeId, workDate],
    queryFn: () => attendanceApi.dailySessionSummary(employeeId, workDate),
    enabled: Boolean(employeeId && workDate),
  })

  if (isLoading) return <div className="table-loading" style={{ height: 160 }} />
  if (isError || !data) return null

  const isCurrentMorning = currentSession?.session_type === 'morning'
  const isCurrentAfternoon = currentSession?.session_type === 'afternoon'

  return (
    <div className="daily-card">
      <div className="daily-card-sessions">
        <SessionCard
          label="Morning"
          session={data.morning}
          isCurrentSession={isCurrentMorning}
        />
        <SessionCard
          label="Afternoon"
          session={data.afternoon}
          isCurrentSession={isCurrentAfternoon}
        />
      </div>
      <div className="daily-card-footer">
        <div className="daily-total">
          <span className="muted">Total worked</span>
          <strong>{fmtMins(data.total_worked_minutes)}</strong>
          {data.lunch_break_minutes > 0 && (
            <span className="muted" style={{ fontSize: 11 }}>
              (excl. {data.lunch_break_minutes}m lunch)
            </span>
          )}
        </div>
        <div className="daily-overall">
          <span className="muted">Day status</span>
          <StatusBadge value={data.overall_status} />
        </div>
      </div>
    </div>
  )
}
