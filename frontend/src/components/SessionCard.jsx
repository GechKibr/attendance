/**
 * SessionCard — displays one attendance session (morning or afternoon) with:
 *   • Scheduled window
 *   • Check-in / check-out times
 *   • Status badge
 *   • Worked duration
 *   • Late / early-leave / overtime callouts
 *
 * Props:
 *   label           — "Morning" | "Afternoon"
 *   session         — SessionSummaryOut from /attendance/daily/:id, or null
 *   isCurrentSession — highlights the card with a "Now" pill
 */
import { Clock, LogIn, LogOut, Sun, Sunset } from 'lucide-react'
import { StatusBadge } from './ui'

function fmt(isoOrDate) {
  if (!isoOrDate) return '—'
  return new Date(isoOrDate).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

function fmtMins(mins) {
  if (mins == null) return '—'
  const h = Math.floor(mins / 60)
  const m = mins % 60
  return h > 0 ? `${h}h ${m}m` : `${m}m`
}

export default function SessionCard({ label, session, isCurrentSession }) {
  const isMorning = label === 'Morning'
  const Icon = isMorning ? Sun : Sunset
  const accentClass = isMorning ? 'session-morning' : 'session-afternoon'

  const schedStart = session?.scheduled_start ? fmt(session.scheduled_start) : '—'
  const schedEnd = session?.scheduled_end ? fmt(session.scheduled_end) : '—'

  // "No activity" = no session record OR explicitly absent with no check-in
  const noActivity = !session || (session.status === 'absent' && !session.check_in)
  // "Incomplete" = checked in but not yet checked out
  const isIncomplete = session && session.check_in && !session.check_out

  return (
    <div className={`session-card ${accentClass} ${isCurrentSession ? 'session-current' : ''}`}>
      <div className="session-card-header">
        <div className="session-label">
          <Icon size={15} />
          <strong>{label}</strong>
          {isCurrentSession && <span className="session-now-pill">Now</span>}
        </div>
        <span className="session-window">{schedStart} – {schedEnd}</span>
      </div>

      {noActivity ? (
        <div className="session-empty">
          <StatusBadge value={session?.status || 'absent'} />
        </div>
      ) : (
        <div className="session-body">
          <div className="session-row">
            <span className="session-row-icon"><LogIn size={13} /></span>
            <span className="session-row-label">Check-in</span>
            <strong>{fmt(session.check_in)}</strong>
          </div>
          <div className="session-row">
            <span className="session-row-icon"><LogOut size={13} /></span>
            <span className="session-row-label">Check-out</span>
            <strong>
              {fmt(session.check_out)}
              {isIncomplete && (
                <span className="session-flag amber" style={{ marginLeft: 6 }}>pending</span>
              )}
            </strong>
          </div>
          <div className="session-row">
            <span className="session-row-icon"><Clock size={13} /></span>
            <span className="session-row-label">Duration</span>
            <strong>{fmtMins(session.worked_minutes)}</strong>
          </div>
          <div className="session-footer">
            <StatusBadge value={session.status} />
            {session.late_minutes > 0 && (
              <span className="session-flag amber">+{session.late_minutes}m late</span>
            )}
            {session.early_leave_minutes > 0 && (
              <span className="session-flag amber">{session.early_leave_minutes}m early</span>
            )}
            {session.overtime_minutes > 0 && (
              <span className="session-flag green">+{session.overtime_minutes}m OT</span>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
