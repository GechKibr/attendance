import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Download, Filter, Sun, Sunset } from 'lucide-react'
import { attendanceApi } from '../api/client'
import { Button, Card, EmptyState, ErrorState, PageHeader, StatusBadge } from '../components/ui'
import SessionCard from '../components/SessionCard'

const SESSION_LABELS = { morning: 'Morning', afternoon: 'Afternoon' }

function fmt(isoDate) {
  if (!isoDate) return '—'
  return new Date(isoDate).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

function fmtMins(mins) {
  if (mins == null) return '—'
  const h = Math.floor(mins / 60)
  const m = mins % 60
  return h > 0 ? `${h}h ${m}m` : `${m}m`
}

/** Render the scheduled window from an ISO string in local time. */
function fmtWindow(isoStr) {
  if (!isoStr) return '—'
  return new Date(isoStr).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

/** Group a flat records array by employee, then by session, for the two-session view */
function groupByEmployee(records) {
  const map = new Map()
  for (const rec of records) {
    const empId = rec.employee_id
    if (!map.has(empId)) {
      map.set(empId, { employee: rec.employee, employeeId: empId, morning: null, afternoon: null })
    }
    const entry = map.get(empId)
    if (rec.session_type === 'morning') entry.morning = rec
    else if (rec.session_type === 'afternoon') entry.afternoon = rec
    else {
      // legacy / shift-based record — show under morning slot
      if (!entry.morning) entry.morning = rec
    }
  }
  return Array.from(map.values())
}

const STATUSES = ['on_time', 'late', 'incomplete', 'half_day', 'absent', 'on_leave', 'holiday', 'day_off']

function overallStatus(statuses) {
  if (!statuses.length) return 'absent'
  if (statuses.includes('late')) return 'late'
  if (statuses.includes('half_day')) return 'half_day'
  if (statuses.includes('incomplete')) return 'incomplete'
  if (statuses.includes('on_time')) return 'on_time'
  if (statuses.includes('on_leave')) return 'on_leave'
  if (statuses.includes('holiday')) return 'holiday'
  if (statuses.includes('day_off')) return 'day_off'
  return 'absent'
}

/** Inline drill-down: shows the per-employee daily session summary from the backend. */
function EmployeeDrillDown({ employeeId, workDate, currentSession }) {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['daily-session', employeeId, workDate],
    queryFn: () => attendanceApi.dailySessionSummary(employeeId, workDate),
    enabled: Boolean(employeeId && workDate),
  })

  if (isLoading) return <div className="table-loading" style={{ height: 120 }} />
  if (isError || !data) return null

  const isCurrentMorning = currentSession?.session_type === 'morning'
  const isCurrentAfternoon = currentSession?.session_type === 'afternoon'

  return (
    <div className="employee-drill-panel">
      <div className="daily-card-sessions">
        <SessionCard label="Morning" session={data.morning} isCurrentSession={isCurrentMorning} />
        <SessionCard label="Afternoon" session={data.afternoon} isCurrentSession={isCurrentAfternoon} />
      </div>
      <div className="daily-card-footer" style={{ marginTop: 12 }}>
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

function downloadBlob(text, filename) {
  const blob = new Blob([text], { type: 'text/csv' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

export default function AttendancePage() {
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [status, setStatus] = useState('')
  const [sessionFilter, setSessionFilter] = useState('')
  const [viewMode, setViewMode] = useState('sessions') // 'sessions' | 'list'
  const [expandedEmpId, setExpandedEmpId] = useState(null)
  const [exporting, setExporting] = useState(false)

  const recordsQuery = useQuery({
    queryKey: ['attendance', date, status, sessionFilter],
    queryFn: () =>
      attendanceApi.records({
        start_date: date,
        end_date: date,
        status: status || undefined,
        session_type: sessionFilter || undefined,
        // Backend PageParams: page is 1-based, size max 200. One day rarely exceeds 200 records.
        page: 1,
        size: 200,
      }),
  })

  const summaryQuery = useQuery({
    queryKey: ['attendance-summary', date],
    queryFn: () => attendanceApi.dailySummary({ work_date: date }),
  })

  const currentSessionQuery = useQuery({
    queryKey: ['current-session'],
    queryFn: () => attendanceApi.currentSession(),
    refetchInterval: 60_000,
  })

  const records = useMemo(() => recordsQuery.data || [], [recordsQuery.data])
  const summary = summaryQuery.data || {}
  const currentSession = currentSessionQuery.data

  // summary.by_status is the correct nested key from AttendanceSummaryOut
  const byStatus = summary.by_status || summary
  const count = (key) => byStatus[key] ?? 0

  const grouped = useMemo(() => groupByEmployee(records), [records])

  // Compute per-employee totals for sessions view
  const employeeRows = useMemo(() =>
    grouped.map((entry) => {
      const morningWorked = entry.morning?.worked_minutes || 0
      const afternoonWorked = entry.afternoon?.worked_minutes || 0
      const totalWorked = morningWorked + afternoonWorked
      const ss = [entry.morning?.status, entry.afternoon?.status].filter(Boolean)
      return { ...entry, totalWorked, overall: overallStatus(ss) }
    }),
    [grouped]
  )

  async function handleExport() {
    setExporting(true)
    try {
      const csv = await attendanceApi.dailyCsv({
        work_date: date,
      })
      const filename = `attendance-${date}.csv`
      downloadBlob(csv, filename)
    } catch {
      // fall back to client-side CSV if the server export fails (e.g. permission)
      const header = 'Employee,Code,Session,Check-in,Check-out,Worked (min),Late (min),Status'
      const rows = records.map((r) =>
        [
          r.employee?.full_name || `Employee #${r.employee_id}`,
          r.employee?.employee_code || '',
          r.session_type || '',
          r.check_in ? new Date(r.check_in).toLocaleString() : '',
          r.check_out ? new Date(r.check_out).toLocaleString() : '',
          r.worked_minutes ?? '',
          r.late_minutes ?? '',
          r.status,
        ]
          .map((v) => `"${String(v).replace(/"/g, '""')}"`)
          .join(','),
      )
      downloadBlob([header, ...rows].join('\n'), `attendance-${date}.csv`)
    } finally {
      setExporting(false)
    }
  }

  function toggleExpand(empId) {
    setExpandedEmpId((prev) => (prev === empId ? null : empId))
  }

  return (
    <div>
      <PageHeader
        eyebrow="Operations"
        title="Attendance"
        description="Daily attendance — morning and afternoon sessions."
        action={
          <Button variant="secondary" onClick={handleExport} loading={exporting}>
            <Download size={16} />Export report
          </Button>
        }
      />

      {/* Current session banner */}
      {currentSession && (
        <div className={`session-banner session-banner-${currentSession.session_type}`}>
          {currentSession.session_type === 'morning' ? <Sun size={16} /> : <Sunset size={16} />}
          <strong>{SESSION_LABELS[currentSession.session_type]} session</strong>
          <span>
            {currentSession.is_active ? 'In progress' : 'Upcoming'} ·{' '}
            {fmtWindow(currentSession.start)}
            {' – '}
            {fmtWindow(currentSession.end)}
          </span>
        </div>
      )}

      {/* Summary strip — reads from by_status (AttendanceSummaryOut shape) */}
      <div className="summary-strip">
        {[
          ['Present', count('on_time') + count('late'), 'green'],
          ['Late', count('late'), 'amber'],
          ['Absent', count('absent'), 'red'],
          ['Incomplete', count('incomplete'), 'violet'],
        ].map(([label, value, tone]) => (
          <div className="summary-item" key={label}>
            <span className={`summary-dot ${tone}`} />
            <div>
              <strong>{value}</strong>
              <span>{label}</span>
            </div>
          </div>
        ))}
      </div>

      <Card>
        {/* Toolbar */}
        <div className="toolbar" style={{ flexWrap: 'wrap', gap: 10 }}>
          <div className="filter-field">
            <Filter size={16} />
            <input
              type="date"
              value={date}
              onChange={(e) => { setDate(e.target.value); setExpandedEmpId(null) }}
            />
          </div>
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>{s.replaceAll('_', ' ')}</option>
            ))}
          </select>
          <select value={sessionFilter} onChange={(e) => setSessionFilter(e.target.value)}>
            <option value="">Both sessions</option>
            <option value="morning">Morning only</option>
            <option value="afternoon">Afternoon only</option>
          </select>
          {/* View toggle */}
          <div className="tab-bar" style={{ marginBottom: 0, border: 0 }}>
            <button
              className={`tab-btn ${viewMode === 'sessions' ? 'active' : ''}`}
              onClick={() => setViewMode('sessions')}
            >
              Sessions view
            </button>
            <button
              className={`tab-btn ${viewMode === 'list' ? 'active' : ''}`}
              onClick={() => setViewMode('list')}
            >
              List view
            </button>
          </div>
        </div>

        {recordsQuery.isError ? (
          <ErrorState error={recordsQuery.error} onRetry={recordsQuery.refetch} />
        ) : recordsQuery.isLoading ? (
          <div className="table-loading large" />
        ) : !records.length ? (
          <EmptyState
            title="No records for this date"
            description="Try another date or remove the filters."
          />
        ) : viewMode === 'sessions' ? (
          /* ---- Sessions view: grouped by employee, click to drill down ---- */
          <div className="sessions-table">
            <div className="sessions-table-head">
              <span>Employee</span>
              <span>Morning</span>
              <span>Afternoon</span>
              <span>Total</span>
            </div>
            {employeeRows.map((row) => (
              <div key={row.employeeId}>
                <div
                  className="sessions-table-row"
                  style={{ cursor: 'pointer' }}
                  onClick={() => toggleExpand(row.employeeId)}
                  title="Click to view full session details"
                >
                  <div className="person-cell">
                    <div className="avatar soft">
                      {row.employee?.full_name?.slice(0, 1) || 'E'}
                    </div>
                    <div>
                      <strong>{row.employee?.full_name || `Employee #${row.employeeId}`}</strong>
                      <span>{row.employee?.employee_code || '—'}</span>
                    </div>
                  </div>

                  {/* Morning mini-card */}
                  <div className="mini-session-cell">
                    {row.morning ? (
                      <>
                        <div className="mini-punch">
                          <span className="muted">In</span>
                          <strong>{fmt(row.morning.check_in)}</strong>
                        </div>
                        <div className="mini-punch">
                          <span className="muted">Out</span>
                          <strong>{fmt(row.morning.check_out)}</strong>
                        </div>
                        <StatusBadge value={row.morning.status} />
                      </>
                    ) : (
                      <StatusBadge value="absent" />
                    )}
                  </div>

                  {/* Afternoon mini-card */}
                  <div className="mini-session-cell">
                    {row.afternoon ? (
                      <>
                        <div className="mini-punch">
                          <span className="muted">In</span>
                          <strong>{fmt(row.afternoon.check_in)}</strong>
                        </div>
                        <div className="mini-punch">
                          <span className="muted">Out</span>
                          <strong>{fmt(row.afternoon.check_out)}</strong>
                        </div>
                        <StatusBadge value={row.afternoon.status} />
                      </>
                    ) : (
                      <StatusBadge value="absent" />
                    )}
                  </div>

                  {/* Totals */}
                  <div className="session-totals-cell">
                    <strong>{fmtMins(row.totalWorked)}</strong>
                    <StatusBadge value={row.overall} />
                  </div>
                </div>

                {/* Inline drill-down: full session detail via backend daily-summary endpoint */}
                {expandedEmpId === row.employeeId && (
                  <EmployeeDrillDown
                    employeeId={row.employeeId}
                    workDate={date}
                    currentSession={currentSession}
                  />
                )}
              </div>
            ))}
          </div>
        ) : (
          /* ---- Flat list view ---- */
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Employee</th>
                  <th>Session</th>
                  <th>Check-in</th>
                  <th>Check-out</th>
                  <th>Worked</th>
                  <th>Late</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {records.map((record) => (
                  <tr key={record.id}>
                    <td>
                      <div className="person-cell">
                        <div className="avatar soft">
                          {record.employee?.full_name?.slice(0, 1) || 'E'}
                        </div>
                        <div>
                          <strong>
                            {record.employee?.full_name || `Employee #${record.employee_id}`}
                          </strong>
                          <span>{record.employee?.employee_code || '—'}</span>
                        </div>
                      </div>
                    </td>
                    <td>
                      {record.session_type ? (
                        <span className={`session-pill session-pill-${record.session_type}`}>
                          {record.session_type === 'morning' ? (
                            <Sun size={11} />
                          ) : (
                            <Sunset size={11} />
                          )}
                          {SESSION_LABELS[record.session_type]}
                        </span>
                      ) : (
                        <span className="muted">—</span>
                      )}
                    </td>
                    <td>{fmt(record.check_in)}</td>
                    <td>{fmt(record.check_out)}</td>
                    <td>{fmtMins(record.worked_minutes)}</td>
                    <td>
                      {record.late_minutes > 0 ? (
                        <span className="session-flag amber">{record.late_minutes}m</span>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td>
                      <StatusBadge value={record.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
