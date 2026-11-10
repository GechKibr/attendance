import { CalendarDays, Check, Send } from 'lucide-react'
import { useEffect, useState } from 'react'
import api from '../api'
import { EmptyState, Status } from './PagePrimitives'
import { formatTime } from './pageUtils'

export default function MyAttendancePage({ onNotify, onError }) {
  const [month, setMonth] = useState(() => new Date().toISOString().slice(0, 7))
  const [records, setRecords] = useState([])
  const [selected, setSelected] = useState(null)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)

  const load = async () => {
    try { const { data } = await api.get('/api/attendance/me', { params: { month } }); setRecords(data) } catch (error) { onError(error) }
  }
  // oxlint-disable-next-line react(set-state-in-effect)
  // oxlint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load() }, [month])

  const requestCorrection = async (event) => {
    event.preventDefault()
    setBusy(true)
    try {
      await api.post('/api/corrections', { record_id: selected.id, requested_check_in: selected.check_in, requested_check_out: selected.check_out, reason })
      setSelected(null); setReason(''); onNotify('Correction request submitted.')
    } catch (error) { onError(error) } finally { setBusy(false) }
  }

  return <section className="page"><div className="page-heading"><div><p className="eyebrow">MY ATTENDANCE</p><h1>My records</h1><p className="muted">Review your attendance and request a correction when something is wrong.</p></div><label className="date-picker"><CalendarDays size={17} /><input type="month" value={month} onChange={(event) => setMonth(event.target.value)} /></label></div>
    <div className="card table-card"><table><thead><tr><th>DATE</th><th>CHECK IN</th><th>CHECK OUT</th><th>STATUS</th><th /></tr></thead><tbody>{records.map((record) => <tr key={record.id}><td>{record.work_date}</td><td>{record.check_in ? formatTime(record.check_in) : '—'}</td><td>{record.check_out ? formatTime(record.check_out) : '—'}</td><td><Status tone={record.status === 'late' ? 'late' : record.status === 'absent' ? 'inactive' : 'active'}>{record.status.replace('_', ' ')}</Status></td><td><button className="button ghost small-button" onClick={() => setSelected(record)}><Send size={13} /> Request correction</button></td></tr>)}</tbody></table>{!records.length && <EmptyState text="No attendance records for this month." />}</div>
    {selected && <div className="modal-backdrop"><div className="modal correction-modal"><div className="modal-head"><div><p className="eyebrow">ATTENDANCE CORRECTION</p><h2>Request a change</h2></div><button className="close-button" onClick={() => setSelected(null)}>×</button></div><form onSubmit={requestCorrection}><p className="muted">Record from {selected.work_date}</p><label className="field">Reason<textarea value={reason} onChange={(event) => setReason(event.target.value)} minLength="3" required /></label><div className="modal-footer"><button type="button" className="button ghost" onClick={() => setSelected(null)}>Cancel</button><button className="button primary" disabled={busy}><Check size={15} /> {busy ? 'Sending...' : 'Submit request'}</button></div></form></div></div>}
  </section>
}
