import { Activity, ArrowUpFromLine, CalendarDays, Clock3, Plus, Users } from 'lucide-react'
import { EmptyState, Stat, Status } from './PagePrimitives'
import { formatTime, initials } from './pageUtils'

function AttendanceRow({ record, employee }) {
  return <div className="attendance-row">
    <div className="table-avatar">{initials(employee?.full_name)}</div>
    <div className="attendance-name"><strong>{employee?.full_name || `Employee #${record.employee_id}`}</strong><small>{employee?.department || 'Employee'}</small></div>
    <div className="row-time">{record.check_in ? formatTime(record.check_in) : '—'}</div>
    <Status tone={record.status === 'late' ? 'late' : 'active'}>{record.status === 'late' ? 'Late' : 'On time'}</Status>
  </div>
}

export default function OverviewPage({ employees, attendance, onNavigate }) {
  const active = employees.filter((employee) => employee.active)
  const checkedIn = attendance.records.filter((record) => record.check_in && !record.check_out).length
  const rate = active.length ? Math.round((attendance.records.length / active.length) * 100) : 0
  return <section className="page">
    <div className="page-heading"><div><p className="eyebrow">GOOD MORNING, ADMIN</p><h1>Overview</h1><p className="muted">Here’s what’s happening with your workforce today.</p></div><button className="button primary" onClick={() => onNavigate('employees')}><Plus size={17} /> Add employee</button></div>
    <div className="stats"><Stat icon={<Users />} label="Total employees" value={active.length} detail="Active employees" /><Stat icon={<Clock3 />} label="Checked in today" value={checkedIn} detail={`${attendance.absent_employee_ids.length} absent`} /><Stat icon={<Activity />} label="Attendance rate" value={`${rate}%`} detail="Based on today" /></div>
    <div className="split-grid"><div className="card"><div className="card-head"><div><h2>Today’s attendance</h2><p className="muted">Live overview of your team</p></div><button className="text-button" onClick={() => onNavigate('attendance')}>View report <ArrowUpFromLine size={14} /></button></div>{attendance.records.length ? attendance.records.slice(0, 5).map((record) => <AttendanceRow key={record.id} record={record} employee={employees.find((item) => item.id === record.employee_id)} />) : <EmptyState text="No attendance records for today." />}</div>
      <div className="card quick-card"><div className="card-head"><h2>Quick actions</h2></div><button onClick={() => onNavigate('employees')} className="quick-action"><div className="quick-icon purple"><Users size={19} /></div><span><strong>Manage employees</strong><small>View and update your team</small></span><ArrowUpFromLine size={15} /></button><button onClick={() => onNavigate('attendance')} className="quick-action"><div className="quick-icon orange"><CalendarDays size={19} /></div><span><strong>Attendance report</strong><small>Review daily attendance</small></span><ArrowUpFromLine size={15} /></button></div></div>
  </section>
}
