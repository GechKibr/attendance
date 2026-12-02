/**
 * ReportsPage — attendance reporting with:
 *   • Daily summary cards (session-aware)
 *   • Daily detail table (morning + afternoon rows, groupable by employee)
 *   • Monthly per-employee summary
 *   • CSV export
 */
import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Download, Sun, Sunset, Users } from 'lucide-react'
import { attendanceApi, employeesApi } from '../api/client'
import {
  Button, Card, EmptyState, ErrorState, PageHeader, StatCard, StatusBadge,
} from '../components/ui'

const SESSION_ICONS = { morning: Sun, afternoon: Sunset }
const SESSION_LABELS = { morning: 'Morning', afternoon: 'Afternoon' }

function fmtTime(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}
function fmtMins(mins) {
  if (mins == null) return '—'
  const h = Math.floor(mins / 60)
  const m = mins % 60
  return h > 0 ? `${h}h ${m}m` : `${m}m`
}

function SessionPill({ value }) {
  if (!value) return <span className="muted">—</span>
  const Icon = SESSION_ICONS[value] || Sun
  return (
    <span className={`session-pill session-pill-${value}`}>
      <Icon size={11} />{SESSION_LABELS[value] || value}
    </span>
  )
}

function downloadBlob(text, filename) {
  const blob = new Blob([text], { type: 'text/csv' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = filename; a.click()
  URL.revokeObjectURL(url)
}

// ---- Daily Report Tab -------------------------------------------------------

function DailyTab() {
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [sessionFilter, setSessionFilter] = useState('')
  const [exporting, setExporting] = useState(false)

  const summaryQuery = useQuery({
    queryKey: ['report-daily-summary', date],
    queryFn: () => attendanceApi.dailySummary({ work_date: date }),
  })

  const rowsQuery = useQuery({
    queryKey: ['report-daily', date],
    queryFn: () => attendanceApi.dailyReport({ work_date: date }),
  })

  const summary = summaryQuery.data || {}
  const byStatus = summary.by_status || summary
  const count = (k) => Number(byStatus[k] ?? 0)

  const rows = useMemo(() => {
    const all = rowsQuery.data || []
    if (!sessionFilter) return all
    return all.filter((r) => r.session_type === sessionFilter)
  }, [rowsQuery.data, sessionFilter])

  async function handleExport() {
    setExporting(true)
    try {
      const csv = await attendanceApi.dailyCsv({ work_date: date })
      downloadBlob(csv, `attendance-${date}.csv`)
    } catch {
      // fallback
      const header = 'Employee,Code,Department,Session,Check-in,Check-out,Worked (min),Late (min),Status'
      const lines = rows.map((r) =>
        [
          r.employee_name, r.employee_code, r.department,
          r.session_type || '', r.check_in ? fmtTime(r.check_in) : '',
          r.check_out ? fmtTime(r.check_out) : '',
          r.worked_minutes ?? '', r.late_minutes ?? '', r.status,
        ].map((v) => `"${String(v ?? '').replace(/"/g, '""')}"`).join(','),
      )
      downloadBlob([header, ...lines].join('\n'), `attendance-${date}.csv`)
    } finally {
      setExporting(false)
    }
  }

  const present = count('on_time') + count('late')

  return (
    <div>
      <div className="reports-grid">
        <StatCard label="Present" value={present} note={`${count('late')} late`} icon={Users} tone="green" />
        <StatCard label="Absent" value={count('absent')} note="Missing check-in" icon={Users} tone="amber" />
        <StatCard label="Incomplete" value={count('incomplete')} note="No check-out" icon={Users} tone="violet" />
        <StatCard label="On leave" value={count('on_leave')} note="Approved leave" icon={Users} />
      </div>

      <Card>
        <div className="toolbar" style={{ flexWrap: 'wrap', gap: 10 }}>
          <input
            type="date"
            value={date}
            onChange={(e) => setDate(e.target.value)}
          />
          <select value={sessionFilter} onChange={(e) => setSessionFilter(e.target.value)}>
            <option value="">Both sessions</option>
            <option value="morning">Morning only</option>
            <option value="afternoon">Afternoon only</option>
          </select>
          <Button variant="secondary" onClick={handleExport} loading={exporting} style={{ marginLeft: 'auto' }}>
            <Download size={15} />Export CSV
          </Button>
        </div>

        {rowsQuery.isLoading ? (
          <div className="table-loading large" />
        ) : rowsQuery.isError ? (
          <ErrorState error={rowsQuery.error} onRetry={rowsQuery.refetch} />
        ) : !rows.length ? (
          <EmptyState title="No records for this date" description="Try another date or change the session filter." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Employee</th>
                  <th>Dept</th>
                  <th>Session</th>
                  <th>Check-in</th>
                  <th>Check-out</th>
                  <th>Worked</th>
                  <th>Late</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.record_id}>
                    <td>
                      <strong>{r.employee_name}</strong>
                      <span className="table-subtext">{r.employee_code}</span>
                    </td>
                    <td>{r.department || '—'}</td>
                    <td><SessionPill value={r.session_type} /></td>
                    <td>{fmtTime(r.check_in)}</td>
                    <td>{fmtTime(r.check_out)}</td>
                    <td>{fmtMins(r.worked_minutes)}</td>
                    <td>
                      {r.late_minutes > 0
                        ? <span className="session-flag amber">{r.late_minutes}m</span>
                        : '—'}
                    </td>
                    <td><StatusBadge value={r.status} /></td>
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

// ---- Monthly Report Tab -----------------------------------------------------

function MonthlyTab() {
  const [year, setYear] = useState(() => new Date().getFullYear())
  const [month, setMonth] = useState(() => new Date().getMonth() + 1)
  const [departmentId, setDepartmentId] = useState('')

  const { data: departments = [] } = useQuery({
    queryKey: ['departments'],
    queryFn: () => employeesApi.departments(),
  })

  const { data: rows = [], isLoading, isError, error, refetch } = useQuery({
    queryKey: ['report-monthly', year, month, departmentId],
    queryFn: () =>
      attendanceApi.monthlyReport({
        year, month,
        department_id: departmentId || undefined,
      }),
  })

  const now = new Date()
  const years = Array.from({ length: 5 }, (_, i) => now.getFullYear() - i)
  const months = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
  ]

  function handleExport() {
    const header = 'Employee,Code,Dept,Present,Late,Absent,Incomplete,Half-day,On Leave,Worked (min),Late (min),Overtime (min)'
    const lines = rows.map((r) =>
      [
        r.employee_name, r.employee_code, r.department,
        r.on_time ?? 0, r.late ?? 0, r.absent ?? 0, r.incomplete ?? 0,
        r.half_day ?? 0, r.on_leave ?? 0,
        r.worked_minutes ?? 0, r.late_minutes ?? 0, r.overtime_minutes ?? 0,
      ].map((v) => `"${String(v ?? '').replace(/"/g, '""')}"`).join(','),
    )
    downloadBlob([header, ...lines].join('\n'), `monthly-${year}-${String(month).padStart(2, '0')}.csv`)
  }

  return (
    <div>
      <Card>
        <div className="toolbar" style={{ flexWrap: 'wrap', gap: 10 }}>
          <select value={year} onChange={(e) => setYear(Number(e.target.value))}>
            {years.map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
          <select value={month} onChange={(e) => setMonth(Number(e.target.value))}>
            {months.map((m, i) => <option key={i + 1} value={i + 1}>{m}</option>)}
          </select>
          <select value={departmentId} onChange={(e) => setDepartmentId(e.target.value)}>
            <option value="">All departments</option>
            {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
          <Button variant="secondary" onClick={handleExport} style={{ marginLeft: 'auto' }} disabled={!rows.length}>
            <Download size={15} />Export CSV
          </Button>
        </div>

        {isLoading ? (
          <div className="table-loading large" />
        ) : isError ? (
          <ErrorState error={error} onRetry={refetch} />
        ) : !rows.length ? (
          <EmptyState title="No data for this period" description="Try another month or department." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Employee</th>
                  <th>Dept</th>
                  <th>Present</th>
                  <th>Late</th>
                  <th>Absent</th>
                  <th>Incomplete</th>
                  <th>On Leave</th>
                  <th>Worked</th>
                  <th>Late (min)</th>
                  <th>Overtime</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={r.employee_id || i}>
                    <td>
                      <strong>{r.employee_name}</strong>
                      <span className="table-subtext">{r.employee_code}</span>
                    </td>
                    <td>{r.department || '—'}</td>
                    <td>{(r.on_time ?? 0) + (r.late ?? 0)}</td>
                    <td>
                      {r.late > 0
                        ? <span className="session-flag amber">{r.late}</span>
                        : '—'}
                    </td>
                    <td>
                      {r.absent > 0
                        ? <span className="session-flag red">{r.absent}</span>
                        : '—'}
                    </td>
                    <td>{r.incomplete ?? '—'}</td>
                    <td>{r.on_leave ?? '—'}</td>
                    <td>{fmtMins(r.worked_minutes)}</td>
                    <td>
                      {r.late_minutes > 0
                        ? <span className="session-flag amber">{r.late_minutes}m</span>
                        : '—'}
                    </td>
                    <td>
                      {r.overtime_minutes > 0
                        ? <span className="session-flag green">{fmtMins(r.overtime_minutes)}</span>
                        : '—'}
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

// ---- Page shell -------------------------------------------------------------

export default function ReportsPage() {
  const [tab, setTab] = useState('daily')

  return (
    <div>
      <PageHeader
        eyebrow="Workspace"
        title="Reports"
        description="Attendance reporting — daily session breakdown and monthly employee summaries."
      />

      <div className="tab-bar">
        <button
          className={`tab-btn ${tab === 'daily' ? 'active' : ''}`}
          onClick={() => setTab('daily')}
        >
          Daily report
        </button>
        <button
          className={`tab-btn ${tab === 'monthly' ? 'active' : ''}`}
          onClick={() => setTab('monthly')}
        >
          Monthly summary
        </button>
      </div>

      {tab === 'daily' ? <DailyTab /> : <MonthlyTab />}
    </div>
  )
}
