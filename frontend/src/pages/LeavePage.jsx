import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Ban, CalendarClock, Check, Edit3, Eye, Gauge, Plus, Tags, X } from 'lucide-react'
import { employeesApi, getErrorMessage, leaveApi } from '../api/client'
import { Button, Card, EmptyState, ErrorState, Modal, PageHeader, SearchBox, StatCard, StatusBadge } from '../components/ui'

const STATUSES = ['pending', 'approved', 'rejected', 'cancelled']

// Local (not UTC) date, so "today" is right in every timezone
const localToday = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }
const hhmm = (value) => (value ? String(value).slice(0, 5) : '')
const THIS_YEAR = new Date().getFullYear()
const num = (value) => (value == null || value === '' ? null : Number(value))
const formatDays = (value) => { const n = num(value); return n == null ? '—' : `${n} day${n === 1 ? '' : 's'}` }
const formatDateTime = (value) => (value ? new Date(value).toLocaleString() : '—')
const inclusiveDays = (start, end) => {
  if (!start || !end) return ''
  const diff = Math.round((new Date(`${end}T00:00:00`) - new Date(`${start}T00:00:00`)) / 86400000) + 1
  return diff > 0 ? String(diff) : ''
}
const rangeLabel = (request) => (request.start_date === request.end_date ? request.start_date : `${request.start_date} → ${request.end_date}`)
const conflictMessage = (error) => getErrorMessage(error).replace('Request failed with status code 409', 'This conflicts with an existing record (duplicate code or overlapping leave).')

function useLookups() {
  const employees = useQuery({ queryKey: ['employees', true], queryFn: () => employeesApi.list({ include_inactive: true }) })
  const types = useQuery({ queryKey: ['leave', 'types'], queryFn: leaveApi.types })
  return { employees, types, employeeOf: (id) => employees.data?.find((e) => e.id === id), typeOf: (id) => types.data?.find((t) => t.id === id) }
}

/* ------------------------------- Requests tab ------------------------------ */

function RequestEditor({ employees, types, onClose }) {
  const queryClient = useQueryClient()
  const today = localToday()
  const [values, setValues] = useState({ employee_id: '', leave_type_id: '', start_date: today, end_date: today, start_time: '', end_time: '', days: '1', reason: '' })
  const [daysTouched, setDaysTouched] = useState(false)
  const [error, setError] = useState('')
  const type = types.find((item) => String(item.id) === values.leave_type_id)
  const set = (patch) => setValues((current) => {
    const next = { ...current, ...patch }
    if (!daysTouched && ('start_date' in patch || 'end_date' in patch)) next.days = inclusiveDays(next.start_date, next.end_date) || next.days
    return next
  })
  const mutation = useMutation({
    mutationFn: () => {
      if (!values.employee_id) throw new Error('Select an employee.')
      if (!values.leave_type_id) throw new Error('Select a leave type.')
      if (!values.start_date || !values.end_date) throw new Error('Start and end dates are required.')
      if (values.end_date < values.start_date) throw new Error('End date cannot be before the start date.')
      if (!(Number(values.days) > 0)) throw new Error('Days must be greater than zero.')
      if (type?.is_hourly && (!values.start_time || !values.end_time)) throw new Error('Hourly leave needs a start and end time.')
      if (values.reason.trim() && values.reason.trim().length < 3) throw new Error('Reason must be at least 3 characters.')
      return leaveApi.createRequest({
        employee_id: Number(values.employee_id),
        leave_type_id: Number(values.leave_type_id),
        start_date: values.start_date,
        end_date: values.end_date,
        start_time: type?.is_hourly ? values.start_time : null,
        end_time: type?.is_hourly ? values.end_time : null,
        days: Number(values.days),
        reason: values.reason.trim() || null,
      })
    },
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['leave'] }); onClose() },
    onError: (nextError) => setError(conflictMessage(nextError)),
  })
  return <Modal open title="New leave request" onClose={onClose}>
    <form className="form-grid" onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}>
      <label className="full-span">Employee<select required value={values.employee_id} onChange={(e) => set({ employee_id: e.target.value })}><option value="">Select employee</option>{employees.filter((e) => e.active).map((e) => <option key={e.id} value={e.id}>{e.full_name} · {e.employee_code}</option>)}</select></label>
      <label className="full-span">Leave type<select required value={values.leave_type_id} onChange={(e) => set({ leave_type_id: e.target.value })}><option value="">Select leave type</option>{types.filter((t) => t.active).map((t) => <option key={t.id} value={t.id}>{t.name}{t.is_hourly ? ' (hourly)' : ''}</option>)}</select></label>
      <label>Start date<input type="date" required value={values.start_date} onChange={(e) => set({ start_date: e.target.value })} /></label>
      <label>End date<input type="date" required min={values.start_date} value={values.end_date} onChange={(e) => set({ end_date: e.target.value })} /></label>
      {type?.is_hourly && <><label>Start time<input type="time" required value={values.start_time} onChange={(e) => set({ start_time: e.target.value })} /></label><label>End time<input type="time" required value={values.end_time} onChange={(e) => set({ end_time: e.target.value })} /></label></>}
      <label className="full-span">Days<input type="number" step="0.5" min="0.5" max="999" required value={values.days} onChange={(e) => { setDaysTouched(true); set({ days: e.target.value }) }} /><small className="muted">Calculated from the dates. Change it for half days{type?.is_hourly ? ' or partial days' : ''}.</small></label>
      <label className="full-span">Reason<textarea rows="3" maxLength={1000} value={values.reason} onChange={(e) => set({ reason: e.target.value })} placeholder="Optional" /></label>
      {type && <p className="muted full-span">{type.requires_approval ? 'This leave type requires approval.' : 'This leave type does not require approval.'} {type.is_paid ? 'Paid leave.' : 'Unpaid leave.'}</p>}
      {error && <div className="form-error full-span">{error}</div>}
      <div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={mutation.isPending}>Submit request</Button></div>
    </form>
  </Modal>
}

function ReviewModal({ request, decision, employee, type, onClose }) {
  const queryClient = useQueryClient()
  const approving = decision === 'approve'
  const [note, setNote] = useState('')
  const [error, setError] = useState('')
  const mutation = useMutation({
    mutationFn: () => {
      const trimmed = note.trim()
      if (!approving && !trimmed) throw new Error('Please give a reason for rejecting this request.')
      if (trimmed && trimmed.length < 3) throw new Error('The note must be at least 3 characters.')
      return leaveApi.review(request.id, { approved: approving, decision_note: trimmed || null })
    },
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['leave'] }); onClose() },
    onError: (nextError) => setError(getErrorMessage(nextError)),
  })
  return <Modal open title={`${approving ? 'Approve' : 'Reject'} leave request`} onClose={onClose}>
    <form className="form-grid" onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}>
      <p className="full-span"><strong>{employee?.full_name || `Employee #${request.employee_id}`}</strong> · {type?.name || `Type #${request.leave_type_id}`}<br /><span className="muted">{rangeLabel(request)} · {formatDays(request.days)}</span></p>
      {request.reason && <p className="muted full-span">“{request.reason}”</p>}
      <label className="full-span">Decision note {approving ? '(optional)' : ''}<textarea autoFocus rows="3" maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} placeholder={approving ? 'Optional' : 'Why is this request rejected?'} /></label>
      {error && <div className="form-error full-span">{error}</div>}
      <div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button variant={approving ? 'primary' : 'danger'} loading={mutation.isPending}>{approving ? <><Check size={15} />Approve</> : <><X size={15} />Reject</>}</Button></div>
    </form>
  </Modal>
}

function CancelModal({ request, employee, onClose }) {
  const queryClient = useQueryClient()
  const mutation = useMutation({ mutationFn: () => leaveApi.cancel(request.id), onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['leave'] }); onClose() } })
  return <Modal open title="Cancel leave request" onClose={onClose}><div className="confirm-content">
    <p>Cancel {employee?.full_name || `employee #${request.employee_id}`}’s leave from {rangeLabel(request)}? {request.status === 'approved' && 'The approved leave will no longer apply to attendance.'}</p>
    {mutation.error && <div className="form-error">{getErrorMessage(mutation.error)}</div>}
    <div className="modal-actions"><Button variant="secondary" onClick={onClose}>Keep request</Button><Button variant="danger" loading={mutation.isPending} onClick={() => mutation.mutate()}><Ban size={15} />Cancel request</Button></div>
  </div></Modal>
}

function RequestDetails({ request, employee, type, onClose }) {
  return <Modal open title={`Leave request #${request.id}`} onClose={onClose}><div className="detail-grid">
    <div><span className="muted">Employee</span><strong>{employee?.full_name || `Employee #${request.employee_id}`}</strong></div>
    <div><span className="muted">Status</span><strong><StatusBadge value={request.status} /></strong></div>
    <div><span className="muted">Leave type</span><strong>{type?.name || request.leave_type?.name || `Type #${request.leave_type_id}`}</strong></div>
    <div><span className="muted">Duration</span><strong>{formatDays(request.days)}</strong></div>
    <div><span className="muted">Dates</span><strong>{rangeLabel(request)}</strong></div>
    <div><span className="muted">Time</span><strong>{request.start_time ? `${hhmm(request.start_time)} – ${hhmm(request.end_time)}` : 'Full day'}</strong></div>
    <div><span className="muted">Submitted</span><strong>{formatDateTime(request.created_at)}</strong></div>
    <div><span className="muted">Reviewed</span><strong>{formatDateTime(request.reviewed_at)}</strong></div>
  </div>
  {request.reason && <div className="detail-section"><h3>Reason</h3><p>{request.reason}</p></div>}
  {request.decision_note && <div className="detail-section"><h3>Decision note</h3><p>{request.decision_note}</p></div>}
  </Modal>
}

function RequestsTab() {
  const [employeeId, setEmployeeId] = useState('')
  const [status, setStatus] = useState('')
  const [search, setSearch] = useState('')
  const [modal, setModal] = useState(null) // { kind: 'new' | 'view' | 'approve' | 'reject' | 'cancel', request? }
  const { employees, types, employeeOf, typeOf } = useLookups()
  const requests = useQuery({ queryKey: ['leave', 'requests', employeeId, status], queryFn: () => leaveApi.requests({ employee_id: employeeId || undefined, status_filter: status || undefined }) })
  // Counts for the summary cards come from an unfiltered query so they stay stable while filtering
  const all = useQuery({ queryKey: ['leave', 'requests', 'all'], queryFn: () => leaveApi.requests() })
  const rows = useMemo(() => [...(requests.data || [])]
    .filter((r) => (employeeOf(r.employee_id)?.full_name || '').toLowerCase().includes(search.toLowerCase()))
    .sort((a, b) => b.created_at.localeCompare(a.created_at)), [requests.data, search, employees.data]) // eslint-disable-line react-hooks/exhaustive-deps
  const count = (s) => (all.data ? all.data.filter((r) => r.status === s).length : '—')
  return <>
    <div className="stats-grid">
      <StatCard label="Pending review" value={count('pending')} note="Needs a decision" icon={CalendarClock} tone="amber" />
      <StatCard label="Approved" value={count('approved')} icon={Check} tone="green" />
      <StatCard label="Rejected" value={count('rejected')} icon={X} tone="violet" />
      <StatCard label="Cancelled" value={count('cancelled')} icon={Ban} />
    </div>
    <Card>
      <div className="toolbar user-toolbar">
        <SearchBox value={search} onChange={setSearch} placeholder="Search employee…" />
        <select value={employeeId} onChange={(e) => setEmployeeId(e.target.value)}><option value="">All employees</option>{(employees.data || []).map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}</select>
        <select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">All statuses</option>{STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}</select>
        <Button onClick={() => setModal({ kind: 'new' })} disabled={!employees.data || !types.data}><Plus size={17} />New request</Button>
      </div>
      {requests.isLoading ? <div className="table-loading large" /> : requests.isError ? <ErrorState error={requests.error} onRetry={requests.refetch} /> : rows.length ? <div className="table-wrap"><table>
        <thead><tr><th>Employee</th><th>Leave type</th><th>Dates</th><th>Duration</th><th>Status</th><th>Submitted</th><th>Actions</th></tr></thead>
        <tbody>{rows.map((request) => { const employee = employeeOf(request.employee_id); const type = typeOf(request.leave_type_id) || request.leave_type; return <tr key={request.id}>
          <td><div className="person-cell"><div className="avatar soft">{employee?.full_name?.slice(0, 1) || 'E'}</div><div><strong>{employee?.full_name || `Employee #${request.employee_id}`}</strong><span>{employee?.employee_code || `Request #${request.id}`}</span></div></div></td>
          <td>{type?.name || `Type #${request.leave_type_id}`}{request.start_time && <span className="table-subtext">{hhmm(request.start_time)} – {hhmm(request.end_time)}</span>}</td>
          <td>{rangeLabel(request)}</td>
          <td>{formatDays(request.days)}</td>
          <td><StatusBadge value={request.status} /></td>
          <td>{formatDateTime(request.created_at)}</td>
          <td><div className="table-actions">
            <Button variant="ghost" onClick={() => setModal({ kind: 'view', request })}><Eye size={15} />View</Button>
            {request.status === 'pending' && <><Button variant="ghost" onClick={() => setModal({ kind: 'approve', request })}><Check size={15} />Approve</Button><Button variant="ghost" onClick={() => setModal({ kind: 'reject', request })}><X size={15} />Reject</Button></>}
            {(request.status === 'pending' || request.status === 'approved') && <Button variant="ghost" onClick={() => setModal({ kind: 'cancel', request })}><Ban size={15} />Cancel</Button>}
          </div></td>
        </tr> })}</tbody>
      </table></div> : <EmptyState title={status || employeeId || search ? 'No matching requests' : 'No leave requests'} description={status || employeeId || search ? 'Try changing the filters.' : 'Leave requests will appear here once they are submitted.'} />}
    </Card>
    {modal?.kind === 'new' && <RequestEditor employees={employees.data || []} types={types.data || []} onClose={() => setModal(null)} />}
    {modal?.kind === 'view' && <RequestDetails request={modal.request} employee={employeeOf(modal.request.employee_id)} type={typeOf(modal.request.leave_type_id)} onClose={() => setModal(null)} />}
    {(modal?.kind === 'approve' || modal?.kind === 'reject') && <ReviewModal request={modal.request} decision={modal.kind} employee={employeeOf(modal.request.employee_id)} type={typeOf(modal.request.leave_type_id)} onClose={() => setModal(null)} />}
    {modal?.kind === 'cancel' && <CancelModal request={modal.request} employee={employeeOf(modal.request.employee_id)} onClose={() => setModal(null)} />}
  </>
}

/* ------------------------------ Leave types tab ---------------------------- */

function TypeEditor({ type, onClose }) {
  const queryClient = useQueryClient()
  const [values, setValues] = useState(type ? {
    code: type.code, name: type.name, is_paid: type.is_paid, is_hourly: type.is_hourly,
    requires_approval: type.requires_approval, annual_allowance_days: type.annual_allowance_days ?? '', active: type.active,
  } : { code: '', name: '', is_paid: true, is_hourly: false, requires_approval: true, annual_allowance_days: '', active: true })
  const [error, setError] = useState('')
  const set = (key, value) => setValues((current) => ({ ...current, [key]: value }))
  const mutation = useMutation({
    mutationFn: () => {
      const code = values.code.trim()
      if (!code) throw new Error('Code is required.')
      if (!/^[A-Za-z][A-Za-z0-9_-]*$/.test(code)) throw new Error('Code must start with a letter and contain only letters, numbers, “_” or “-”.')
      if (!values.name.trim()) throw new Error('Name is required.')
      const allowance = values.annual_allowance_days === '' ? null : Number(values.annual_allowance_days)
      if (allowance != null && (allowance < 0 || allowance > 9999)) throw new Error('Allowance must be between 0 and 9999 days.')
      const payload = { code, name: values.name.trim(), is_paid: values.is_paid, is_hourly: values.is_hourly, requires_approval: values.requires_approval, annual_allowance_days: allowance, active: values.active }
      return type ? leaveApi.updateType(type.id, payload) : leaveApi.createType(payload)
    },
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['leave'] }); onClose() },
    onError: (nextError) => setError(conflictMessage(nextError)),
  })
  return <Modal open title={type ? 'Edit leave type' : 'Create leave type'} onClose={onClose}>
    <form className="form-grid" onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}>
      <label className="full-span">Name<input autoFocus required maxLength={100} value={values.name} onChange={(e) => set('name', e.target.value)} placeholder="e.g. Annual leave" /></label>
      <label>Code<input required maxLength={20} value={values.code} onChange={(e) => set('code', e.target.value.toUpperCase())} placeholder="e.g. ANNUAL" /></label>
      <label>Annual allowance (days)<input type="number" min="0" max="9999" step="0.5" value={values.annual_allowance_days} onChange={(e) => set('annual_allowance_days', e.target.value)} placeholder="Empty = unlimited" /></label>
      <label className="check-label"><input type="checkbox" checked={values.is_paid} onChange={(e) => set('is_paid', e.target.checked)} /> Paid leave</label>
      <label className="check-label"><input type="checkbox" checked={values.requires_approval} onChange={(e) => set('requires_approval', e.target.checked)} /> Requires approval</label>
      <label className="check-label"><input type="checkbox" checked={values.is_hourly} onChange={(e) => set('is_hourly', e.target.checked)} /> Hourly (time range)</label>
      <label className="check-label"><input type="checkbox" checked={values.active} onChange={(e) => set('active', e.target.checked)} /> Active</label>
      {error && <div className="form-error full-span">{error}</div>}
      <div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={mutation.isPending}>{type ? 'Save changes' : 'Create leave type'}</Button></div>
    </form>
  </Modal>
}

function TypesTab() {
  const [search, setSearch] = useState('')
  const [editor, setEditor] = useState(null)
  const types = useQuery({ queryKey: ['leave', 'types'], queryFn: leaveApi.types })
  const rows = (types.data || []).filter((t) => `${t.name} ${t.code}`.toLowerCase().includes(search.toLowerCase()))
  return <>
    <Card>
      <div className="toolbar"><SearchBox value={search} onChange={setSearch} placeholder="Search leave types…" /><span className="muted">{types.data?.length ?? 0} total</span><Button onClick={() => setEditor({})}><Plus size={17} />Create leave type</Button></div>
      {types.isLoading ? <div className="table-loading" /> : types.isError ? <ErrorState error={types.error} onRetry={types.refetch} /> : rows.length ? <div className="table-wrap"><table>
        <thead><tr><th>Leave type</th><th>Allowance</th><th>Paid</th><th>Approval</th><th>Unit</th><th>Status</th><th>Actions</th></tr></thead>
        <tbody>{rows.map((t) => <tr key={t.id}>
          <td><strong>{t.name}</strong><span className="table-subtext">{t.code}</span></td>
          <td>{t.annual_allowance_days == null ? 'Unlimited' : formatDays(t.annual_allowance_days)}</td>
          <td>{t.is_paid ? 'Paid' : 'Unpaid'}</td>
          <td>{t.requires_approval ? 'Required' : 'Automatic'}</td>
          <td>{t.is_hourly ? 'Hourly' : 'Daily'}</td>
          <td><StatusBadge value={t.active ? 'active' : 'inactive'} /></td>
          <td><Button variant="ghost" onClick={() => setEditor(t)}><Edit3 size={15} />Edit</Button></td>
        </tr>)}</tbody>
      </table></div> : <EmptyState title={search ? 'No matching leave types' : 'No leave types yet'} description={search ? 'Try a different search term.' : 'Create a leave type such as Annual or Sick leave.'} />}
    </Card>
    <p className="admin-note">Leave type deletion is not available in the current backend contract. Deactivate a type instead.</p>
    {editor && <TypeEditor type={editor.id ? editor : null} onClose={() => setEditor(null)} />}
  </>
}

/* ------------------------------- Balances tab ------------------------------ */

function BalancesTab() {
  const [employeeId, setEmployeeId] = useState('')
  const [typeId, setTypeId] = useState('')
  const [year, setYear] = useState(String(THIS_YEAR))
  const { employees, types } = useLookups()
  const ready = Boolean(employeeId && typeId && year)
  const balance = useQuery({ queryKey: ['leave', 'balance', employeeId, typeId, year], queryFn: () => leaveApi.balance({ employee_id: Number(employeeId), leave_type_id: Number(typeId), year: Number(year) }), enabled: ready })
  const data = balance.data
  return <Card>
    <div className="card-heading"><div><h2>Leave balance</h2><p className="muted">Choose an employee, leave type and year to see allowance and usage.</p></div><Gauge size={20} className="muted" /></div>
    <div className="toolbar user-toolbar">
      <select value={employeeId} onChange={(e) => setEmployeeId(e.target.value)}><option value="">Select employee</option>{(employees.data || []).filter((e) => e.active).map((e) => <option key={e.id} value={e.id}>{e.full_name} · {e.employee_code}</option>)}</select>
      <select value={typeId} onChange={(e) => setTypeId(e.target.value)}><option value="">Select leave type</option>{(types.data || []).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select>
      <label className="filter-field">Year<input type="number" min="2000" max="2100" value={year} onChange={(e) => setYear(e.target.value)} /></label>
    </div>
    {!ready ? <EmptyState title="Select an employee and leave type" description="The balance will appear here." /> : balance.isLoading ? <div className="table-loading" /> : balance.isError ? <ErrorState error={balance.error} onRetry={balance.refetch} /> : data && <div className="stats-grid">
      <StatCard label="Allowance" value={data.allowance_days == null ? 'Unlimited' : formatDays(data.allowance_days)} icon={CalendarClock} />
      <StatCard label="Used" value={formatDays(data.used_days)} icon={Tags} tone="amber" />
      <StatCard label="Remaining" value={data.remaining_days == null ? 'Unlimited' : formatDays(data.remaining_days)} icon={Gauge} tone="green" />
    </div>}
  </Card>
}

/* ----------------------------------- Page ---------------------------------- */

const tabs = [
  { id: 'requests', label: 'Requests', icon: CalendarClock, component: RequestsTab },
  { id: 'types', label: 'Leave types', icon: Tags, component: TypesTab },
  { id: 'balances', label: 'Balances', icon: Gauge, component: BalancesTab },
]

export default function LeavePage() {
  const [active, setActive] = useState('requests')
  const Active = tabs.find((tab) => tab.id === active).component
  return <div>
    <PageHeader eyebrow="WORKSPACE" title="Leave management" description="Review requests, configure leave types, and track employee balances." />
    <div className="tab-bar" role="tablist">{tabs.map(({ id, label, icon: Icon }) => <button key={id} type="button" role="tab" aria-selected={active === id} className={`tab-btn ${active === id ? 'active' : ''}`} onClick={() => setActive(id)}><Icon size={16} />{label}</button>)}</div>
    <Active />
  </div>
}
