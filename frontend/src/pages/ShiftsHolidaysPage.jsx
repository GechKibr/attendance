import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarDays, CalendarPlus, Clock3, Edit3, Moon, Plus, Sun, UserPlus } from 'lucide-react'
import { employeesApi, getErrorMessage, schedulingApi } from '../api/client'
import { Button, Card, EmptyState, ErrorState, Modal, PageHeader, SearchBox, StatCard, StatusBadge } from '../components/ui'

// Working-day numbering sent to the backend. The OpenAPI schema only says "array of integers (max 7)".
// ISO numbering (1 = Monday … 7 = Sunday) is assumed. If your backend uses Python's 0 = Monday … 6 = Sunday,
// change the `value` fields below (and DEFAULT_WORKING_DAYS).
const WEEKDAYS = [
  { value: 1, label: 'Mon' }, { value: 2, label: 'Tue' }, { value: 3, label: 'Wed' }, { value: 4, label: 'Thu' },
  { value: 5, label: 'Fri' }, { value: 6, label: 'Sat' }, { value: 7, label: 'Sun' },
]
const DEFAULT_WORKING_DAYS = [1, 2, 3, 4, 5]

const emptyShift = { name: '', start_time: '08:00', end_time: '17:00', grace_minutes: 15, break_minutes: 60, min_full_day_minutes: '', working_days: DEFAULT_WORKING_DAYS, active: true }
const emptyHoliday = { holiday_date: '', name: '', is_half_day: false }

const hhmm = (value) => (value ? String(value).slice(0, 5) : '—')
const dayLabel = (value) => WEEKDAYS.find((day) => day.value === value)?.label || value
const formatHolidayDate = (value) => new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { weekday: 'short', year: 'numeric', month: 'short', day: 'numeric' })
// Local (not UTC) date, so the "today" logic is right in every timezone
const localToday = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }
const toNumberOrNull = (value) => (value === '' || value == null ? null : Number(value))

function shiftHours(shift) {
  const [sh, sm] = shift.start_time.split(':').map(Number)
  const [eh, em] = shift.end_time.split(':').map(Number)
  let minutes = eh * 60 + em - (sh * 60 + sm)
  if (minutes <= 0) minutes += 24 * 60
  minutes -= shift.break_minutes || 0
  return `${Math.floor(minutes / 60)}h ${minutes % 60}m`
}

/* ---------------------------------- Shifts --------------------------------- */

function ShiftEditor({ shift, onClose }) {
  const queryClient = useQueryClient()
  const [values, setValues] = useState(shift ? {
    name: shift.name,
    start_time: hhmm(shift.start_time),
    end_time: hhmm(shift.end_time),
    grace_minutes: shift.grace_minutes,
    break_minutes: shift.break_minutes,
    min_full_day_minutes: shift.min_full_day_minutes ?? '',
    working_days: shift.working_days || [],
    active: shift.active,
  } : emptyShift)
  const [error, setError] = useState('')
  const set = (key, value) => setValues((current) => ({ ...current, [key]: value }))
  const toggleDay = (day) => set('working_days', values.working_days.includes(day) ? values.working_days.filter((item) => item !== day) : [...values.working_days, day].sort((a, b) => a - b))
  const mutation = useMutation({
    mutationFn: () => {
      if (!values.name.trim()) throw new Error('Shift name is required.')
      if (!values.start_time || !values.end_time) throw new Error('Start and end time are required.')
      if (values.start_time === values.end_time) throw new Error('Start and end time cannot be the same.')
      if (!values.working_days.length) throw new Error('Select at least one working day.')
      const payload = {
        name: values.name.trim(),
        start_time: values.start_time,
        end_time: values.end_time,
        grace_minutes: Number(values.grace_minutes) || 0,
        break_minutes: Number(values.break_minutes) || 0,
        min_full_day_minutes: toNumberOrNull(values.min_full_day_minutes),
        working_days: values.working_days,
        active: values.active,
      }
      return shift ? schedulingApi.updateShift(shift.id, payload) : schedulingApi.createShift(payload)
    },
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['scheduling', 'shifts'] }); onClose() },
    onError: (nextError) => setError(getErrorMessage(nextError)),
  })
  const crossesMidnight = values.end_time && values.start_time && values.end_time < values.start_time
  return <Modal open title={shift ? 'Edit shift' : 'Create shift'} onClose={onClose}>
    <form className="form-grid" onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}>
      <label className="full-span">Shift name<input autoFocus required maxLength={100} value={values.name} onChange={(e) => set('name', e.target.value)} placeholder="e.g. Day shift" /></label>
      <label>Start time<input type="time" required value={values.start_time} onChange={(e) => set('start_time', e.target.value)} /></label>
      <label>End time<input type="time" required value={values.end_time} onChange={(e) => set('end_time', e.target.value)} /></label>
      {crossesMidnight && <p className="muted full-span">This shift ends after midnight and will be treated as an overnight shift.</p>}
      <label>Grace period (minutes)<input type="number" min={0} max={1440} value={values.grace_minutes} onChange={(e) => set('grace_minutes', e.target.value)} /></label>
      <label>Break (minutes)<input type="number" min={0} max={1440} value={values.break_minutes} onChange={(e) => set('break_minutes', e.target.value)} /></label>
      <label className="full-span">Minimum full-day minutes<input type="number" min={0} max={1440} value={values.min_full_day_minutes} onChange={(e) => set('min_full_day_minutes', e.target.value)} placeholder="Optional — below this, the day counts as a half day" /></label>
      <div className="role-picker full-span">
        <div className="role-picker-heading"><strong>Working days</strong><span className="muted">{values.working_days.length} selected</span></div>
        <div className="role-chips">{WEEKDAYS.map((day) => <label className="permission-check" key={day.value}><input type="checkbox" checked={values.working_days.includes(day.value)} onChange={() => toggleDay(day.value)} /><span><strong>{day.label}</strong></span></label>)}</div>
      </div>
      <label className="check-label full-span"><input type="checkbox" checked={values.active} onChange={(e) => set('active', e.target.checked)} /> Active shift</label>
      {error && <div className="form-error full-span">{error}</div>}
      <div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={mutation.isPending}>{shift ? 'Save changes' : 'Create shift'}</Button></div>
    </form>
  </Modal>
}

function ShiftsTab() {
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [editor, setEditor] = useState(null)
  const shifts = useQuery({ queryKey: ['scheduling', 'shifts'], queryFn: schedulingApi.shifts })
  const rows = useMemo(() => (shifts.data || []).filter((shift) => {
    const matchesSearch = shift.name.toLowerCase().includes(search.toLowerCase())
    const matchesStatus = statusFilter === 'all' || (statusFilter === 'active' ? shift.active : !shift.active)
    return matchesSearch && matchesStatus
  }), [shifts.data, search, statusFilter])
  const total = shifts.data?.length
  return <>
    <div className="stats-grid device-stats">
      <StatCard label="Total shifts" value={total ?? '—'} icon={Clock3} />
      <StatCard label="Active" value={shifts.data?.filter((shift) => shift.active).length ?? '—'} icon={Sun} tone="green" />
      <StatCard label="Overnight" value={shifts.data?.filter((shift) => shift.crosses_midnight).length ?? '—'} icon={Moon} tone="violet" />
    </div>
    <Card>
      <div className="toolbar device-toolbar">
        <SearchBox value={search} onChange={setSearch} placeholder="Search shifts…" />
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}><option value="all">All statuses</option><option value="active">Active only</option><option value="inactive">Inactive only</option></select>
        <Button onClick={() => setEditor({})}><Plus size={17} />Create shift</Button>
      </div>
      {shifts.isLoading ? <div className="table-loading large" /> : shifts.isError ? <ErrorState error={shifts.error} onRetry={shifts.refetch} /> : rows.length ? <div className="table-wrap"><table>
        <thead><tr><th>Shift</th><th>Time</th><th>Working days</th><th>Grace</th><th>Break</th><th>Net hours</th><th>Status</th><th>Actions</th></tr></thead>
        <tbody>{rows.map((shift) => <tr key={shift.id}>
          <td><strong>{shift.name}</strong><span className="table-subtext">ID #{shift.id}{shift.min_full_day_minutes != null ? ` · full day ≥ ${shift.min_full_day_minutes} min` : ''}</span></td>
          <td>{hhmm(shift.start_time)} – {hhmm(shift.end_time)}{shift.crosses_midnight && <span className="table-subtext">Overnight</span>}</td>
          <td><div className="role-chips">{shift.working_days?.length ? [...shift.working_days].sort((a, b) => a - b).map((day) => <span className="user-chip" key={day}>{dayLabel(day)}</span>) : <span className="muted">None</span>}</div></td>
          <td>{shift.grace_minutes} min</td>
          <td>{shift.break_minutes} min</td>
          <td>{shiftHours(shift)}</td>
          <td><StatusBadge value={shift.active ? 'active' : 'inactive'} /></td>
          <td><Button variant="ghost" onClick={() => setEditor(shift)}><Edit3 size={15} />Edit</Button></td>
        </tr>)}</tbody>
      </table></div> : <EmptyState title={search || statusFilter !== 'all' ? 'No matching shifts' : 'No shifts yet'} description={search || statusFilter !== 'all' ? 'Try changing your search or status filter.' : 'Create the first shift to define working hours.'} />}
    </Card>
    <p className="admin-note">Shift deletion is not available in the current backend contract. Deactivate a shift instead.</p>
    {editor && <ShiftEditor shift={editor.id ? editor : null} onClose={() => setEditor(null)} />}
  </>
}

/* --------------------------------- Holidays -------------------------------- */

function HolidayEditor({ holiday, onClose }) {
  const queryClient = useQueryClient()
  const [values, setValues] = useState(holiday ? { holiday_date: holiday.holiday_date, name: holiday.name, is_half_day: holiday.is_half_day } : emptyHoliday)
  const [error, setError] = useState('')
  const mutation = useMutation({
    mutationFn: () => {
      if (!values.holiday_date) throw new Error('Holiday date is required.')
      if (!values.name.trim()) throw new Error('Holiday name is required.')
      const payload = { holiday_date: values.holiday_date, name: values.name.trim(), is_half_day: values.is_half_day }
      return holiday ? schedulingApi.updateHoliday(holiday.id, payload) : schedulingApi.createHoliday(payload)
    },
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['scheduling', 'holidays'] }); onClose() },
    onError: (nextError) => setError(getErrorMessage(nextError).replace('Request failed with status code 409', 'A holiday already exists on this date.')),
  })
  return <Modal open title={holiday ? 'Edit holiday' : 'Add holiday'} onClose={onClose}>
    <form className="form-grid" onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}>
      <label className="full-span">Holiday name<input autoFocus required maxLength={200} value={values.name} onChange={(e) => setValues({ ...values, name: e.target.value })} placeholder="e.g. New Year’s Day" /></label>
      <label className="full-span">Date<input type="date" required value={values.holiday_date} onChange={(e) => setValues({ ...values, holiday_date: e.target.value })} /></label>
      <label className="check-label full-span"><input type="checkbox" checked={values.is_half_day} onChange={(e) => setValues({ ...values, is_half_day: e.target.checked })} /> Half-day holiday</label>
      {error && <div className="form-error full-span">{error}</div>}
      <div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={mutation.isPending}>{holiday ? 'Save changes' : 'Add holiday'}</Button></div>
    </form>
  </Modal>
}

function HolidaysTab() {
  const thisYear = new Date().getFullYear()
  const todayIso = localToday()
  const [search, setSearch] = useState('')
  const [year, setYear] = useState(String(thisYear))
  const [editor, setEditor] = useState(null)
  const holidays = useQuery({ queryKey: ['scheduling', 'holidays'], queryFn: schedulingApi.holidays })
  const years = useMemo(() => [...new Set([thisYear, ...(holidays.data || []).map((holiday) => Number(holiday.holiday_date.slice(0, 4)))])].sort((a, b) => b - a), [holidays.data, thisYear])
  const rows = useMemo(() => (holidays.data || [])
    .filter((holiday) => (year === 'all' || holiday.holiday_date.startsWith(year)) && holiday.name.toLowerCase().includes(search.toLowerCase()))
    .sort((a, b) => a.holiday_date.localeCompare(b.holiday_date)), [holidays.data, search, year])
  const upcoming = (holidays.data || []).filter((holiday) => holiday.holiday_date >= todayIso).sort((a, b) => a.holiday_date.localeCompare(b.holiday_date))[0]
  return <>
    <div className="stats-grid device-stats">
      <StatCard label={`Holidays in ${year === 'all' ? 'all years' : year}`} value={holidays.data ? rows.length : '—'} icon={CalendarDays} />
      <StatCard label="Half-day holidays" value={holidays.data ? rows.filter((holiday) => holiday.is_half_day).length : '—'} icon={Sun} tone="amber" />
      <StatCard label="Next holiday" value={upcoming ? upcoming.name : '—'} note={upcoming ? formatHolidayDate(upcoming.holiday_date) : 'None scheduled'} icon={CalendarPlus} tone="green" />
    </div>
    <Card>
      <div className="toolbar device-toolbar">
        <SearchBox value={search} onChange={setSearch} placeholder="Search holidays…" />
        <select value={year} onChange={(e) => setYear(e.target.value)}><option value="all">All years</option>{years.map((item) => <option key={item} value={item}>{item}</option>)}</select>
        <Button onClick={() => setEditor({})}><Plus size={17} />Add holiday</Button>
      </div>
      {holidays.isLoading ? <div className="table-loading large" /> : holidays.isError ? <ErrorState error={holidays.error} onRetry={holidays.refetch} /> : rows.length ? <div className="table-wrap"><table>
        <thead><tr><th>Date</th><th>Holiday</th><th>Type</th><th>When</th><th>Actions</th></tr></thead>
        <tbody>{rows.map((holiday) => <tr key={holiday.id}>
          <td>{formatHolidayDate(holiday.holiday_date)}</td>
          <td><strong>{holiday.name}</strong><span className="table-subtext">ID #{holiday.id}</span></td>
          <td><StatusBadge value={holiday.is_half_day ? 'half_day' : 'holiday'} /></td>
          <td><span className="muted">{holiday.holiday_date < todayIso ? 'Past' : holiday.holiday_date === todayIso ? 'Today' : 'Upcoming'}</span></td>
          <td><Button variant="ghost" onClick={() => setEditor(holiday)}><Edit3 size={15} />Edit</Button></td>
        </tr>)}</tbody>
      </table></div> : <EmptyState title={search || year !== 'all' ? 'No matching holidays' : 'No holidays yet'} description={search || year !== 'all' ? 'Try another year or search term.' : 'Add organization holidays so attendance is marked correctly.'} />}
    </Card>
    <p className="admin-note">Holiday deletion is not available in the current backend contract.</p>
    {editor && <HolidayEditor holiday={editor.id ? editor : null} onClose={() => setEditor(null)} />}
  </>
}

/* ------------------------------- Assignments ------------------------------- */

function AssignmentEditor({ shifts, employees, defaultEmployeeId, onClose }) {
  const queryClient = useQueryClient()
  const [values, setValues] = useState({ employee_id: defaultEmployeeId || '', shift_id: '', from_date: localToday(), to_date: '' })
  const [error, setError] = useState('')
  const mutation = useMutation({
    mutationFn: () => {
      if (!values.employee_id) throw new Error('Select an employee.')
      if (!values.shift_id) throw new Error('Select a shift.')
      if (!values.from_date) throw new Error('Start date is required.')
      if (values.to_date && values.to_date < values.from_date) throw new Error('End date cannot be before the start date.')
      return schedulingApi.createAssignment({ employee_id: Number(values.employee_id), shift_id: Number(values.shift_id), from_date: values.from_date, to_date: values.to_date || null })
    },
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['scheduling', 'assignments'] }); onClose() },
    onError: (nextError) => setError(getErrorMessage(nextError)),
  })
  return <Modal open title="Assign shift" onClose={onClose}>
    <form className="form-grid" onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}>
      <label className="full-span">Employee<select required value={values.employee_id} onChange={(e) => setValues({ ...values, employee_id: e.target.value })}><option value="">Select employee</option>{employees.map((employee) => <option key={employee.id} value={employee.id}>{employee.full_name} · {employee.employee_code}</option>)}</select></label>
      <label className="full-span">Shift<select required value={values.shift_id} onChange={(e) => setValues({ ...values, shift_id: e.target.value })}><option value="">Select shift</option>{shifts.filter((shift) => shift.active).map((shift) => <option key={shift.id} value={shift.id}>{shift.name} ({hhmm(shift.start_time)}–{hhmm(shift.end_time)})</option>)}</select></label>
      <label>From<input type="date" required value={values.from_date} onChange={(e) => setValues({ ...values, from_date: e.target.value })} /></label>
      <label>To<input type="date" value={values.to_date} onChange={(e) => setValues({ ...values, to_date: e.target.value })} /></label>
      <p className="muted full-span">Leave “To” empty for an open-ended assignment.</p>
      {error && <div className="form-error full-span">{error}</div>}
      <div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={mutation.isPending}>Assign shift</Button></div>
    </form>
  </Modal>
}

function AssignmentsTab() {
  const [employeeId, setEmployeeId] = useState('')
  const [editor, setEditor] = useState(false)
  const employees = useQuery({ queryKey: ['employees', false], queryFn: () => employeesApi.list({ include_inactive: false }) })
  const shifts = useQuery({ queryKey: ['scheduling', 'shifts'], queryFn: schedulingApi.shifts })
  const assignments = useQuery({ queryKey: ['scheduling', 'assignments', employeeId], queryFn: () => schedulingApi.assignments({ employee_id: employeeId || undefined }) })
  const todayIso = localToday()
  const rows = useMemo(() => [...(assignments.data || [])].sort((a, b) => b.from_date.localeCompare(a.from_date)), [assignments.data])
  const employeeName = (id) => employees.data?.find((employee) => employee.id === id)
  const shiftFor = (id) => shifts.data?.find((shift) => shift.id === id)
  const state = (item) => (item.from_date > todayIso ? 'upcoming' : item.to_date && item.to_date < todayIso ? 'ended' : 'active')
  return <>
    <Card>
      <div className="toolbar device-toolbar">
        <select value={employeeId} onChange={(e) => setEmployeeId(e.target.value)}><option value="">All employees</option>{(employees.data || []).map((employee) => <option key={employee.id} value={employee.id}>{employee.full_name}</option>)}</select>
        <span className="muted">{rows.length} assignment{rows.length === 1 ? '' : 's'}</span>
        <Button onClick={() => setEditor(true)} disabled={!employees.data || !shifts.data}><UserPlus size={17} />Assign shift</Button>
      </div>
      {assignments.isLoading ? <div className="table-loading large" /> : assignments.isError ? <ErrorState error={assignments.error} onRetry={assignments.refetch} /> : rows.length ? <div className="table-wrap"><table>
        <thead><tr><th>Employee</th><th>Shift</th><th>From</th><th>To</th><th>Status</th></tr></thead>
        <tbody>{rows.map((item) => { const employee = employeeName(item.employee_id); const shift = shiftFor(item.shift_id); return <tr key={item.id}>
          <td><strong>{employee?.full_name || `Employee #${item.employee_id}`}</strong>{employee && <span className="table-subtext">{employee.employee_code}</span>}</td>
          <td>{shift ? <>{shift.name}<span className="table-subtext">{hhmm(shift.start_time)} – {hhmm(shift.end_time)}</span></> : `Shift #${item.shift_id}`}</td>
          <td>{item.from_date}</td>
          <td>{item.to_date || 'Open-ended'}</td>
          <td><StatusBadge value={state(item)} /></td>
        </tr> })}</tbody>
      </table></div> : <EmptyState title="No shift assignments" description="Assign a shift to an employee to apply working hours." />}
    </Card>
    <p className="admin-note">Assignment editing and removal are not available in the current backend contract.</p>
    {editor && <AssignmentEditor shifts={shifts.data || []} employees={employees.data || []} defaultEmployeeId={employeeId} onClose={() => setEditor(false)} />}
  </>
}

/* ----------------------------------- Page ---------------------------------- */

const tabs = [
  { id: 'shifts', label: 'Shifts', icon: Clock3, component: ShiftsTab },
  { id: 'holidays', label: 'Holidays', icon: CalendarDays, component: HolidaysTab },
  { id: 'assignments', label: 'Assignments', icon: UserPlus, component: AssignmentsTab },
]

export default function ShiftsHolidaysPage() {
  const [active, setActive] = useState('shifts')
  const Active = tabs.find((tab) => tab.id === active).component
  return <div>
    <PageHeader eyebrow="WORKSPACE" title="Shifts & holidays" description="Define working hours, organization holidays, and who works which shift." />
    <div className="tab-bar" role="tablist">{tabs.map(({ id, label, icon: Icon }) => <button key={id} type="button" role="tab" aria-selected={active === id} className={`tab-btn ${active === id ? 'active' : ''}`} onClick={() => setActive(id)}><Icon size={16} />{label}</button>)}</div>
    <Active />
  </div>
}