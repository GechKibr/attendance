import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Award, Download, Edit3, FileText, Plus, ShieldAlert, ShieldCheck, Timer, Trash2 } from 'lucide-react'
import { certificatesApi, employeesApi, getErrorMessage } from '../api/client'
import { Button, Card, EmptyState, ErrorState, Modal, PageHeader, SearchBox, StatCard, StatusBadge } from '../components/ui'

const MAX_BYTES = 5 * 1024 * 1024
const ACCEPT = 'application/pdf,image/jpeg,image/png'
const CATEGORIES = ['Training', 'License', 'Education', 'Safety', 'Medical', 'Other']
const emptyForm = { employee_id: '', title: '', category: '', issuer: '', certificate_number: '', issue_date: '', expiry_date: '', notes: '' }

const sizeLabel = (bytes) => (bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`)
const daysUntil = (date) => Math.ceil((new Date(`${date}T00:00:00`) - new Date().setHours(0, 0, 0, 0)) / 86400000)
function expiryNote(certificate) {
  if (!certificate.expiry_date) return 'No expiry'
  const days = daysUntil(certificate.expiry_date)
  if (days < 0) return `Expired ${-days} day${days === -1 ? '' : 's'} ago`
  if (days === 0) return 'Expires today'
  return `${days} day${days === 1 ? '' : 's'} left`
}

async function openFile(certificate, download) {
  const blob = await certificatesApi.file(certificate.id)
  const url = URL.createObjectURL(blob)
  if (download) {
    const link = document.createElement('a')
    link.href = url
    link.download = certificate.file_name
    link.click()
  } else window.open(url, '_blank', 'noopener')
  setTimeout(() => URL.revokeObjectURL(url), 60000)
}

function CertificateEditor({ certificate, employees, defaultEmployeeId, onClose }) {
  const queryClient = useQueryClient()
  const editing = Boolean(certificate)
  const [values, setValues] = useState(certificate ? {
    employee_id: String(certificate.employee_id), title: certificate.title, category: certificate.category || '', issuer: certificate.issuer || '',
    certificate_number: certificate.certificate_number || '', issue_date: certificate.issue_date, expiry_date: certificate.expiry_date || '', notes: certificate.notes || '',
  } : { ...emptyForm, employee_id: defaultEmployeeId || '' })
  const [file, setFile] = useState(null)
  const [error, setError] = useState('')
  const set = (key, value) => setValues((current) => ({ ...current, [key]: value }))
  const pickFile = (event) => {
    const next = event.target.files?.[0]
    if (!next) return setFile(null)
    if (next.size > MAX_BYTES) { setError('File must be 5 MB or smaller.'); event.target.value = ''; return setFile(null) }
    setError(''); setFile(next)
  }
  const mutation = useMutation({
    mutationFn: () => {
      if (!values.employee_id) throw new Error('Select an employee.')
      if (!values.title.trim()) throw new Error('Certificate title is required.')
      if (!values.issue_date) throw new Error('Issue date is required.')
      if (values.expiry_date && values.expiry_date < values.issue_date) throw new Error('Expiry date cannot be before the issue date.')
      if (editing) {
        return certificatesApi.update(certificate.id, {
          title: values.title.trim(), category: values.category || null, issuer: values.issuer.trim() || null,
          certificate_number: values.certificate_number.trim() || null, issue_date: values.issue_date,
          expiry_date: values.expiry_date || null, notes: values.notes.trim() || null,
        })
      }
      if (!file) throw new Error('Attach the certificate file (PDF, JPG or PNG).')
      return certificatesApi.create({ ...values, title: values.title.trim(), issuer: values.issuer.trim(), certificate_number: values.certificate_number.trim(), notes: values.notes.trim() }, file)
    },
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['certificates'] }); onClose() },
    onError: (nextError) => setError(getErrorMessage(nextError)),
  })
  return <Modal open title={editing ? 'Edit certificate' : 'Add certificate'} onClose={onClose}>
    <form className="form-grid" onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}>
      <label className="full-span">Employee<select required disabled={editing} value={values.employee_id} onChange={(e) => set('employee_id', e.target.value)}><option value="">Select employee</option>{employees.map((e) => <option key={e.id} value={e.id}>{e.full_name} · {e.employee_code}</option>)}</select></label>
      <label className="full-span">Certificate title<input autoFocus required maxLength={200} value={values.title} onChange={(e) => set('title', e.target.value)} placeholder="e.g. First Aid Level 2" /></label>
      <label>Category<select value={values.category} onChange={(e) => set('category', e.target.value)}><option value="">Select category</option>{CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}</select></label>
      <label>Certificate number<input maxLength={100} value={values.certificate_number} onChange={(e) => set('certificate_number', e.target.value)} placeholder="Optional" /></label>
      <label className="full-span">Issuing organization<input maxLength={200} value={values.issuer} onChange={(e) => set('issuer', e.target.value)} placeholder="Optional" /></label>
      <label>Issue date<input type="date" required value={values.issue_date} onChange={(e) => set('issue_date', e.target.value)} /></label>
      <label>Expiry date<input type="date" min={values.issue_date || undefined} value={values.expiry_date} onChange={(e) => set('expiry_date', e.target.value)} /><small className="muted">Leave empty if it never expires.</small></label>
      {!editing ? <label className="full-span">Certificate file<input type="file" required accept={ACCEPT} onChange={pickFile} /><small className="muted">PDF, JPG or PNG, up to 5 MB.{file ? ` Selected: ${file.name} (${sizeLabel(file.size)})` : ''}</small></label> : <p className="muted full-span">To replace the file, delete this certificate and upload a new one.</p>}
      <label className="full-span">Notes<textarea rows="3" maxLength={500} value={values.notes} onChange={(e) => set('notes', e.target.value)} placeholder="Optional" /></label>
      {error && <div className="form-error full-span">{error}</div>}
      <div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={mutation.isPending}>{editing ? 'Save changes' : 'Upload certificate'}</Button></div>
    </form>
  </Modal>
}

function DeleteModal({ certificate, onClose }) {
  const queryClient = useQueryClient()
  const mutation = useMutation({ mutationFn: () => certificatesApi.remove(certificate.id), onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['certificates'] }); onClose() } })
  return <Modal open title="Delete certificate" onClose={onClose}><div className="confirm-content">
    <p>Permanently delete “{certificate.title}” and its stored file? This cannot be undone.</p>
    {mutation.error && <div className="form-error">{getErrorMessage(mutation.error)}</div>}
    <div className="modal-actions"><Button variant="secondary" onClick={onClose}>Cancel</Button><Button variant="danger" loading={mutation.isPending} onClick={() => mutation.mutate()}><Trash2 size={15} />Delete</Button></div>
  </div></Modal>
}

export default function CertificatesPage() {
  const [employeeId, setEmployeeId] = useState('')
  const [status, setStatus] = useState('')
  const [search, setSearch] = useState('')
  const [editor, setEditor] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [fileError, setFileError] = useState('')
  const employees = useQuery({ queryKey: ['employees', true], queryFn: () => employeesApi.list({ include_inactive: true }) })
  const certificates = useQuery({ queryKey: ['certificates', employeeId, status], queryFn: () => certificatesApi.list({ employee_id: employeeId || undefined, status_filter: status || undefined }) })
  const all = useQuery({ queryKey: ['certificates', 'all'], queryFn: () => certificatesApi.list() })
  const employeeOf = (id) => employees.data?.find((e) => e.id === id)
  const rows = useMemo(() => (certificates.data || []).filter((c) => `${c.title} ${c.issuer || ''} ${c.certificate_number || ''} ${employeeOf(c.employee_id)?.full_name || ''}`.toLowerCase().includes(search.toLowerCase())), [certificates.data, search, employees.data]) // eslint-disable-line react-hooks/exhaustive-deps
  const count = (s) => (all.data ? all.data.filter((c) => c.status === s).length : '—')
  const handleFile = async (certificate, download) => { setFileError(''); try { await openFile(certificate, download) } catch (error) { setFileError(getErrorMessage(error)) } }
  return <div>
    <PageHeader eyebrow="People" title="Certificates" description="Keep each employee’s certificates and qualifications, and track expiry dates." action={<Button onClick={() => setEditor({})} disabled={!employees.data}><Plus size={17} />Add certificate</Button>} />
    <div className="stats-grid">
      <StatCard label="Total" value={all.data?.length ?? '—'} icon={Award} />
      <StatCard label="Valid" value={count('valid')} icon={ShieldCheck} tone="green" />
      <StatCard label="Expiring in 30 days" value={count('expiring')} note="Needs renewal" icon={Timer} tone="amber" />
      <StatCard label="Expired" value={count('expired')} icon={ShieldAlert} tone="violet" />
    </div>
    <Card>
      <div className="toolbar user-toolbar">
        <SearchBox value={search} onChange={setSearch} placeholder="Search title, issuer, employee…" />
        <select value={employeeId} onChange={(e) => setEmployeeId(e.target.value)}><option value="">All employees</option>{(employees.data || []).map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}</select>
        <select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">All statuses</option><option value="valid">Valid</option><option value="expiring">Expiring soon</option><option value="expired">Expired</option></select>
      </div>
      {fileError && <div className="form-error">{fileError}</div>}
      {certificates.isLoading ? <div className="table-loading large" /> : certificates.isError ? <ErrorState error={certificates.error} onRetry={certificates.refetch} /> : rows.length ? <div className="table-wrap"><table>
        <thead><tr><th>Employee</th><th>Certificate</th><th>Issued</th><th>Expires</th><th>Status</th><th>File</th><th>Actions</th></tr></thead>
        <tbody>{rows.map((c) => { const employee = employeeOf(c.employee_id); return <tr key={c.id}>
          <td><div className="person-cell"><div className="avatar soft">{employee?.full_name?.slice(0, 1) || 'E'}</div><div><strong>{employee?.full_name || `Employee #${c.employee_id}`}</strong><span>{employee?.employee_code || ''}</span></div></div></td>
          <td><strong>{c.title}</strong><span className="table-subtext">{[c.category, c.issuer, c.certificate_number && `#${c.certificate_number}`].filter(Boolean).join(' · ') || '—'}</span></td>
          <td>{c.issue_date}</td>
          <td>{c.expiry_date || '—'}<span className="table-subtext">{expiryNote(c)}</span></td>
          <td><StatusBadge value={c.status} /></td>
          <td><span className="table-subtext"><FileText size={13} /> {sizeLabel(c.file_size)}</span></td>
          <td><div className="table-actions">
            <Button variant="ghost" onClick={() => handleFile(c, false)}><FileText size={15} />View</Button>
            <Button variant="ghost" onClick={() => handleFile(c, true)}><Download size={15} />Download</Button>
            <Button variant="ghost" onClick={() => setEditor(c)}><Edit3 size={15} />Edit</Button>
            <Button variant="ghost" onClick={() => setDeleting(c)}><Trash2 size={15} />Delete</Button>
          </div></td>
        </tr> })}</tbody>
      </table></div> : <EmptyState title={search || employeeId || status ? 'No matching certificates' : 'No certificates yet'} description={search || employeeId || status ? 'Try changing the filters.' : 'Upload the first employee certificate to start tracking expiry dates.'} />}
    </Card>
    {editor && <CertificateEditor certificate={editor.id ? editor : null} employees={(employees.data || []).filter((e) => e.active || e.id === editor.employee_id)} defaultEmployeeId={employeeId} onClose={() => setEditor(null)} />}
    {deleting && <DeleteModal certificate={deleting} onClose={() => setDeleting(null)} />}
  </div>
}
