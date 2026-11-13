import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Eye } from 'lucide-react'
import { adminApi, attendanceApi } from '../api/client'
import { Button, Card, EmptyState, ErrorState, Modal, PageHeader, SearchBox } from '../components/ui'
import { useAuthStore } from '../store/authStore'

const statuses = ['on_time', 'late', 'incomplete', 'half_day', 'absent', 'on_leave', 'holiday', 'day_off']

function formatDate(value) {
  return value ? new Date(value).toLocaleString() : '—'
}

function RecordDetails({ record, onClose }) {
  return <Modal open title="Attendance record details" onClose={onClose}><div className="detail-grid"><div><span className="muted">Employee</span><strong>{record.employee?.full_name || `Employee #${record.employee_id}`}</strong></div><div><span className="muted">Work date</span><strong>{record.work_date}</strong></div><div><span className="muted">Check-in</span><strong>{formatDate(record.check_in)}</strong></div><div><span className="muted">Check-out</span><strong>{formatDate(record.check_out)}</strong></div><div><span className="muted">Status</span><strong>{record.status.replaceAll('_', ' ')}</strong></div><div><span className="muted">Worked duration</span><strong>{record.worked_minutes == null ? '—' : `${record.worked_minutes} minutes`}</strong></div><div><span className="muted">Late minutes</span><strong>{record.late_minutes}</strong></div><div><span className="muted">Overtime minutes</span><strong>{record.overtime_minutes}</strong></div></div>{record.notes && <p className="admin-note">{record.notes}</p>}</Modal>
}

export default function AttendanceRecordsPage() {
  const user = useAuthStore((state) => state.user)
  const [search, setSearch] = useState('')
  const [employeeId, setEmployeeId] = useState('')
  const [status, setStatus] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [page, setPage] = useState(0)
  const [selected, setSelected] = useState(null)
  const { data: employees = [] } = useQuery({ queryKey: ['admin', 'Employees'], queryFn: () => adminApi.employees({ include_inactive: true }) })
  const { data: records = [], isLoading, error, refetch } = useQuery({ queryKey: ['attendance', 'records', employeeId, status, startDate, endDate, page], queryFn: () => attendanceApi.records({ employee_id: employeeId || undefined, status: status || undefined, start_date: startDate || undefined, end_date: endDate || undefined, offset: page * 50, size: 50 }) })
  const filtered = useMemo(() => records.filter((record) => `${record.employee?.full_name || ''} ${record.employee?.employee_code || ''}`.toLowerCase().includes(search.toLowerCase())), [records, search])
  const resetFilters = () => { setPage(0); setSearch('') }
  if (!user?.is_superuser) return <Card><EmptyState title="Administrator access required" description="Attendance records are restricted to superusers." /></Card>
  return <>
    <PageHeader eyebrow="EMPLOYEE ATTENDANCE" title="Attendance Records" description="Review backend-calculated attendance records and work durations." />
    <Card><div className="toolbar user-toolbar"><SearchBox value={search} onChange={setSearch} placeholder="Search employee…" /><select value={employeeId} onChange={(e) => { setEmployeeId(e.target.value); setPage(0) }}><option value="">All employees</option>{employees.map((employee) => <option value={employee.id} key={employee.id}>{employee.full_name}</option>)}</select><select value={status} onChange={(e) => { setStatus(e.target.value); setPage(0) }}><option value="">All statuses</option>{statuses.map((item) => <option value={item} key={item}>{item.replaceAll('_', ' ')}</option>)}</select><label className="filter-field">From<input type="date" value={startDate} onChange={(e) => { setStartDate(e.target.value); setPage(0) }} /></label><label className="filter-field">To<input type="date" value={endDate} onChange={(e) => { setEndDate(e.target.value); setPage(0) }} /></label><Button variant="ghost" onClick={resetFilters}>Reset</Button></div>{isLoading ? <div className="table-loading" /> : error ? <ErrorState error={error} onRetry={refetch} /> : !filtered.length ? <EmptyState title="No attendance records" description="Try changing the date, status, or employee filters." /> : <div className="table-wrap"><table><thead><tr><th>Employee</th><th>Work date</th><th>Check-in</th><th>Check-out</th><th>Status</th><th>Worked</th><th>Actions</th></tr></thead><tbody>{filtered.map((record) => <tr key={record.id}><td><strong>{record.employee?.full_name || `Employee #${record.employee_id}`}</strong><span className="table-subtext">{record.employee?.employee_code || '—'}</span></td><td>{record.work_date}</td><td>{formatDate(record.check_in)}</td><td>{formatDate(record.check_out)}</td><td><span className={`status status-${record.status}`}>{record.status.replaceAll('_', ' ')}</span></td><td>{record.worked_minutes == null ? '—' : `${record.worked_minutes} min`}</td><td><Button variant="ghost" onClick={() => setSelected(record)}><Eye size={15} />View</Button></td></tr>)}</tbody></table></div>}<div className="pagination"><Button variant="secondary" disabled={page === 0} onClick={() => setPage((current) => current - 1)}>Previous</Button><span className="muted">Page {page + 1}</span><Button variant="secondary" disabled={records.length < 50} onClick={() => setPage((current) => current + 1)}>Next</Button></div></Card>{selected && <RecordDetails record={selected} onClose={() => setSelected(null)} />}</>
}
