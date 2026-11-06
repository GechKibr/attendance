import { Activity, CalendarDays, Camera } from 'lucide-react'
import { EmptyState, Status } from './PagePrimitives'
import { formatTime, initials } from './pageUtils'
import ScanModal from './ScanModal'
import { useState } from 'react'

export default function AttendancePage({ employees, attendance, date, setDate, onRefresh, onResult, onError }) {
  const [scanOpen, setScanOpen] = useState(null)
  return <section className="page"><div className="page-heading"><div><p className="eyebrow">TIME TRACKING</p><h1>Attendance</h1><p className="muted">Review attendance and record employee check-ins.</p></div><div className="date-picker"><CalendarDays size={17} /><input type="date" value={date} onChange={(event) => setDate(event.target.value)} /></div></div>
    <div className="attendance-actions"><div><strong>Quick check-in</strong><span>Use face recognition to record attendance</span></div><button className="button secondary" onClick={() => setScanOpen('check-in')}><Camera size={17} /> Check in</button><button className="button dark" onClick={() => setScanOpen('check-out')}><Camera size={17} /> Check out</button></div>
    <div className="card table-card"><div className="card-head report-head"><div><h2>Daily report</h2><p className="muted">{attendance.records.length} present · {attendance.absent_employee_ids.length} absent</p></div><button className="icon-button" onClick={onRefresh}><Activity size={17} /></button></div><table><thead><tr><th>EMPLOYEE</th><th>CHECK IN</th><th>CHECK OUT</th><th>STATUS</th></tr></thead><tbody>{employees.filter((employee) => employee.active).map((employee) => { const record = attendance.records.find((item) => item.employee_id === employee.id); return <tr key={employee.id}><td><div className="employee-cell"><div className="table-avatar">{initials(employee.full_name)}</div><div><strong>{employee.full_name}</strong><small>{employee.employee_code}</small></div></div></td><td>{record?.check_in ? formatTime(record.check_in) : <span className="muted">—</span>}</td><td>{record?.check_out ? formatTime(record.check_out) : <span className="muted">—</span>}</td><td>{record ? <Status tone={record.status === 'late' ? 'late' : 'active'}>{record.status === 'late' ? 'Late' : 'On time'}</Status> : <Status tone="inactive">Absent</Status>}</td></tr> })}</tbody></table>{!employees.filter((employee) => employee.active).length && <EmptyState text="No active employees to report." />}</div>
    {scanOpen && <ScanModal action={scanOpen} onClose={() => setScanOpen(null)} onResult={(message) => { setScanOpen(null); onResult(message); onRefresh() }} onError={onError} />}
  </section>
}
