import { CalendarDays, Check, Clock3, Plus, ShieldAlert, Trash2, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import api from '../api'
import { EmptyState, Status } from './PagePrimitives'

const emptyShift = { name: '', start_time: '09:00', end_time: '17:00', grace_minutes: 15, working_days: [0, 1, 2, 3, 4] }

export default function Phase2Page({ user, employees, onNotify, onError }) {
  const [shifts, setShifts] = useState([])
  const [holidays, setHolidays] = useState([])
  const [corrections, setCorrections] = useState([])
  const [shift, setShift] = useState(emptyShift)
  const [assignment, setAssignment] = useState({ employee_id: '', shift_id: '', from_date: new Date().toISOString().slice(0, 10), to_date: '' })
  const [holiday, setHoliday] = useState({ holiday_date: '', name: '' })
  const [filter, setFilter] = useState('pending')
  const [busy, setBusy] = useState(false)

  const isHr = user.role === 'hr_admin'
  const canReview = isHr || user.role === 'manager'

  const load = async () => {
    try {
      const requests = []
      if (isHr) requests.push(api.get('/api/shifts'), api.get('/api/holidays'))
      if (canReview) requests.push(api.get('/api/corrections', { params: filter ? { status: filter } : {} }))
      const responses = await Promise.all(requests)
      let index = 0
      if (isHr) { setShifts(responses[index++].data); setHolidays(responses[index++].data) }
      if (canReview) setCorrections(responses[index].data)
    } catch (error) {
      onError(error)
    }
  }

  // oxlint-disable-next-line react(set-state-in-effect)
  // oxlint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load() }, [filter])

  const createShift = async (event) => {
    event.preventDefault()
    setBusy(true)
    try {
      await api.post('/api/shifts', { ...shift, grace_minutes: Number(shift.grace_minutes) })
      setShift(emptyShift); onNotify('Shift created.'); await load()
    } catch (error) { onError(error) } finally { setBusy(false) }
  }

  const createHoliday = async (event) => {
    event.preventDefault()
    setBusy(true)
    try {
      await api.post('/api/holidays', holiday)
      setHoliday({ holiday_date: '', name: '' }); onNotify('Holiday added.'); await load()
    } catch (error) { onError(error) } finally { setBusy(false) }
  }

  const assignShift = async (event) => {
    event.preventDefault()
    setBusy(true)
    try {
      await api.put(`/api/employees/${assignment.employee_id}/shift`, {
        shift_id: Number(assignment.shift_id),
        from_date: assignment.from_date,
        to_date: assignment.to_date || null,
      })
      onNotify('Shift assigned.')
      setAssignment({ ...assignment, employee_id: '', shift_id: '' })
    } catch (error) { onError(error) } finally { setBusy(false) }
  }

  const removeHoliday = async (item) => {
    try { await api.delete(`/api/holidays/${item.id}`); onNotify('Holiday removed.'); await load() } catch (error) { onError(error) }
  }

  const decide = async (item, status) => {
    try { await api.patch(`/api/corrections/${item.id}`, { status }); onNotify(`Correction ${status}.`); await load() } catch (error) { onError(error) }
  }

  return <section className="page">
    <div className="page-heading"><div><p className="eyebrow">RULES AND ACCESS</p><h1>{isHr ? 'Work rules' : 'Correction approvals'}</h1><p className="muted">{isHr ? 'Manage shifts, working days, and company holidays.' : 'Review attendance changes for your department.'}</p></div></div>
    {isHr && <div className="phase-grid">
      <div className="card phase-card"><div className="card-head"><div><h2><Clock3 size={16} /> Shifts</h2><p className="muted">Set start, end, grace, and working days.</p></div></div>
        <form className="compact-form" onSubmit={createShift}><div className="form-grid"><label className="field">Name<input value={shift.name} onChange={(event) => setShift({ ...shift, name: event.target.value })} required /></label><label className="field">Grace minutes<input type="number" min="0" value={shift.grace_minutes} onChange={(event) => setShift({ ...shift, grace_minutes: event.target.value })} /></label><label className="field">Starts<input type="time" value={shift.start_time} onChange={(event) => setShift({ ...shift, start_time: event.target.value })} required /></label><label className="field">Ends<input type="time" value={shift.end_time} onChange={(event) => setShift({ ...shift, end_time: event.target.value })} required /></label></div><div className="weekday-picker">{['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((day, index) => <label key={day}><input type="checkbox" checked={shift.working_days.includes(index)} onChange={() => setShift({ ...shift, working_days: shift.working_days.includes(index) ? shift.working_days.filter((item) => item !== index) : [...shift.working_days, index].sort() })} />{day}</label>)}</div><button className="button primary" disabled={busy}><Plus size={15} /> Add shift</button></form>
        <form className="compact-form assignment-form" onSubmit={assignShift}><h3>Assign a shift</h3><div className="form-grid"><label className="field">Employee<select value={assignment.employee_id} onChange={(event) => setAssignment({ ...assignment, employee_id: event.target.value })} required><option value="">Select employee</option>{employees.filter((item) => item.active).map((item) => <option key={item.id} value={item.id}>{item.full_name} · {item.employee_code}</option>)}</select></label><label className="field">Shift<select value={assignment.shift_id} onChange={(event) => setAssignment({ ...assignment, shift_id: event.target.value })} required><option value="">Select shift</option>{shifts.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label className="field">From<input type="date" value={assignment.from_date} onChange={(event) => setAssignment({ ...assignment, from_date: event.target.value })} required /></label><label className="field">To<input type="date" value={assignment.to_date} onChange={(event) => setAssignment({ ...assignment, to_date: event.target.value })} /></label></div><button className="button secondary" disabled={busy || !shifts.length}><Check size={15} /> Assign shift</button></form>
        <div className="mini-list">{shifts.map((item) => <div className="mini-list-row" key={item.id}><strong>{item.name}</strong><span>{item.start_time.slice(0, 5)}–{item.end_time.slice(0, 5)} · {item.grace_minutes}m grace</span></div>)}{!shifts.length && <EmptyState text="No shifts configured." />}</div>
      </div>
      <div className="card phase-card"><div className="card-head"><div><h2><CalendarDays size={16} /> Holidays</h2><p className="muted">Attendance is not expected on these dates.</p></div></div>
        <form className="compact-form" onSubmit={createHoliday}><div className="form-grid"><label className="field">Date<input type="date" value={holiday.holiday_date} onChange={(event) => setHoliday({ ...holiday, holiday_date: event.target.value })} required /></label><label className="field">Name<input value={holiday.name} onChange={(event) => setHoliday({ ...holiday, name: event.target.value })} required /></label></div><button className="button secondary" disabled={busy}><Plus size={15} /> Add holiday</button></form>
        <div className="mini-list">{holidays.map((item) => <div className="mini-list-row" key={item.id}><div><strong>{item.name}</strong><span>{item.holiday_date}</span></div><button className="row-icon" title="Remove holiday" onClick={() => removeHoliday(item)}><Trash2 size={15} /></button></div>)}{!holidays.length && <EmptyState text="No holidays configured." />}</div>
      </div>
    </div>}
    {canReview && <div className="card phase-card corrections-card"><div className="card-head"><div><h2><ShieldAlert size={16} /> Attendance corrections</h2><p className="muted">Every change is reviewed before it reaches the record.</p></div><select className="filter-select" value={filter} onChange={(event) => setFilter(event.target.value)}><option value="pending">Pending</option><option value="approved">Approved</option><option value="rejected">Rejected</option><option value="">All</option></select></div>
      <div className="correction-list">{corrections.map((item) => <div className="correction-row" key={item.id}><div><strong>Record #{item.record_id}</strong><p>{item.reason}</p><small>{item.requested_check_in ? new Date(item.requested_check_in).toLocaleString() : 'No check-in'} → {item.requested_check_out ? new Date(item.requested_check_out).toLocaleString() : 'No check-out'}</small></div><div className="correction-actions">{item.status === 'pending' ? <><button className="button secondary small-button" onClick={() => decide(item, 'approved')}><Check size={14} /> Approve</button><button className="button danger small-button" onClick={() => decide(item, 'rejected')}><X size={14} /> Reject</button></> : <Status tone={item.status === 'approved' ? 'active' : 'inactive'}>{item.status}</Status>}</div></div>)}{!corrections.length && <EmptyState text="No corrections in this queue." />}</div>
    </div>}
  </section>
}

