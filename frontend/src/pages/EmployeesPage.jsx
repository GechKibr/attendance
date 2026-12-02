import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Camera, Edit3, Mail, Phone, Plus, Trash2, Upload, UserX } from 'lucide-react'
import { employeesApi, getErrorMessage } from '../api/client'
import { Button, Card, EmptyState, ErrorState, Modal, PageHeader, SearchBox, StatusBadge } from '../components/ui'

// Rules copied from the backend EmployeeCreate / EmployeeUpdate schema
const CODE_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_-]*$/
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const NATIONAL_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9/-]*$/
const SEX_OPTIONS = [['male', 'Male'], ['female', 'Female']]
const emptyForm = { employee_code: '', first_name: '', last_name: '', email: '', phone: '', sex: '', national_id: '', incoming_org: '', department_id: '', position_id: '', hired_on: '', terminated_on: '', active: true }

const PHOTO_ACCEPT = 'image/jpeg,image/png,image/webp'
const PHOTO_MAX_MB = 5

function validate(values) {
  const code = values.employee_code.trim()
  if (!code) return 'Employee code is required.'
  if (code.length > 30) return 'Employee code must be 30 characters or fewer.'
  if (!CODE_PATTERN.test(code)) return 'Employee code must start with a letter or number and contain only letters, numbers, "_" or "-" (no spaces).'
  if (!values.first_name.trim()) return 'First name is required.'
  if (!values.last_name.trim()) return 'Last name is required.'
  if (!EMAIL_PATTERN.test(values.email.trim())) return 'Enter a valid email address.'
  const phone = values.phone.trim()
  if (phone && (phone.length < 10 || phone.length > 20)) return 'Phone must be between 10 and 20 characters, or left empty.'
  const nationalId = values.national_id.trim()
  if (nationalId && (nationalId.length < 5 || nationalId.length > 30 || !NATIONAL_ID_PATTERN.test(nationalId))) return 'National ID must be 5–30 characters: letters, numbers, "/" or "-".'
  if (values.incoming_org.trim().length > 200) return 'Incoming organization must be 200 characters or fewer.'
  if (!values.department_id) return 'Select a department.'
  if (values.hired_on && values.terminated_on && values.terminated_on < values.hired_on) return 'Termination date cannot be before the hire date.'
  return ''
}

function toPayload(values) {
  return {
    employee_code: values.employee_code.trim(),
    first_name: values.first_name.trim(),
    last_name: values.last_name.trim(),
    email: values.email.trim().toLowerCase(),
    phone: values.phone.trim() || null,
    sex: values.sex || null,
    national_id: values.national_id.trim().toUpperCase() || null,
    incoming_org: values.incoming_org.trim() || null,
    department_id: Number(values.department_id),
    position_id: values.position_id ? Number(values.position_id) : null,
    hired_on: values.hired_on || null,
    terminated_on: values.terminated_on || null,
    active: values.active,
  }
}

// ---------------------------------------------------------------------------
// EmployeeAvatar — shows photo or initials fallback
// ---------------------------------------------------------------------------
function EmployeeAvatar({ employee, size = 34, className = '' }) {
  const [blobUrl, setBlobUrl] = useState(null)
  const [failed, setFailed] = useState(false)
  const prevPhotoUrl = useRef(null)

  useEffect(() => {
    if (!employee?.profile_photo_url || failed) {
      setBlobUrl(null)
      return
    }
    // Avoid re-fetching when the URL hasn't changed
    if (prevPhotoUrl.current === employee.profile_photo_url) return
    prevPhotoUrl.current = employee.profile_photo_url

    let objectUrl = null
    employeesApi.fetchPhoto(employee.profile_photo_url)
      .then((url) => { objectUrl = url; setBlobUrl(url) })
      .catch(() => setFailed(true))

    return () => { if (objectUrl) URL.revokeObjectURL(objectUrl) }
  }, [employee?.profile_photo_url, failed])

  // Reset failed state when employee changes
  useEffect(() => { setFailed(false) }, [employee?.id])

  const initials = employee?.full_name?.slice(0, 1) || '?'
  const style = { width: size, height: size, borderRadius: '50%', flexShrink: 0, overflow: 'hidden', display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }

  if (blobUrl && !failed) {
    return (
      <div style={style} className={className}>
        <img
          src={blobUrl}
          alt={employee?.full_name}
          style={{ width: '100%', height: '100%', objectFit: 'cover' }}
          onError={() => setFailed(true)}
        />
      </div>
    )
  }

  return (
    <div style={{ ...style, background: 'var(--primary-soft)', color: 'var(--primary)', fontWeight: 700, fontSize: size * 0.4 }} className={`avatar soft ${className}`}>
      {initials}
    </div>
  )
}

// ---------------------------------------------------------------------------
// ProfilePhotoManager — upload/preview/delete inside the edit modal
// ---------------------------------------------------------------------------
function ProfilePhotoManager({ employee, onPhotoChanged }) {
  const queryClient = useQueryClient()
  const fileInputRef = useRef(null)
  const [preview, setPreview] = useState(null)   // local preview before upload
  const [selectedFile, setSelectedFile] = useState(null)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [error, setError] = useState('')

  // Revoke preview URL when it changes or component unmounts
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview) }, [preview])

  function handleFileChange(event) {
    const file = event.target.files?.[0]
    if (!file) return
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      setError('Only JPEG, PNG, or WebP images are allowed.')
      return
    }
    if (file.size > PHOTO_MAX_MB * 1024 * 1024) {
      setError(`Photo must be ${PHOTO_MAX_MB} MB or smaller.`)
      return
    }
    setError('')
    if (preview) URL.revokeObjectURL(preview)
    setPreview(URL.createObjectURL(file))
    setSelectedFile(file)
  }

  const uploadMutation = useMutation({
    mutationFn: () => employeesApi.uploadPhoto(employee.id, selectedFile),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ['employees'] })
      setPreview(null)
      setSelectedFile(null)
      if (preview) URL.revokeObjectURL(preview)
      onPhotoChanged?.(updated)
    },
    onError: (err) => setError(getErrorMessage(err)),
  })

  const deleteMutation = useMutation({
    mutationFn: () => employeesApi.deletePhoto(employee.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['employees'] })
      setConfirmDelete(false)
      onPhotoChanged?.({ ...employee, profile_photo_url: null })
    },
    onError: (err) => setError(getErrorMessage(err)),
  })

  function cancelPreview() {
    if (preview) URL.revokeObjectURL(preview)
    setPreview(null)
    setSelectedFile(null)
    setError('')
    if (fileInputRef.current) fileInputRef.current.value = ''
  }

  const hasPhoto = Boolean(employee?.profile_photo_url)
  const anyPending = uploadMutation.isPending || deleteMutation.isPending

  return (
    <div className="photo-manager">
      <div className="photo-manager-preview">
        {preview ? (
          <img src={preview} alt="Preview" className="photo-preview-img" />
        ) : (
          <EmployeeAvatar employee={employee} size={80} />
        )}
      </div>

      <div className="photo-manager-actions">
        {!preview && (
          <>
            <input
              ref={fileInputRef}
              type="file"
              accept={PHOTO_ACCEPT}
              style={{ display: 'none' }}
              onChange={handleFileChange}
              disabled={anyPending}
            />
            <Button
              type="button"
              variant="secondary"
              onClick={() => fileInputRef.current?.click()}
              disabled={anyPending}
            >
              <Camera size={15} />
              {hasPhoto ? 'Change photo' : 'Upload photo'}
            </Button>
            {hasPhoto && (
              <Button
                type="button"
                variant="ghost"
                style={{ color: 'var(--red)' }}
                onClick={() => setConfirmDelete(true)}
                disabled={anyPending}
              >
                <Trash2 size={15} />
                Remove
              </Button>
            )}
          </>
        )}
        {preview && (
          <div style={{ display: 'flex', gap: 8 }}>
            <Button
              type="button"
              variant="ghost"
              onClick={cancelPreview}
              disabled={uploadMutation.isPending}
            >
              Cancel
            </Button>
            <Button
              type="button"
              loading={uploadMutation.isPending}
              onClick={() => uploadMutation.mutate()}
            >
              <Upload size={15} />
              Save photo
            </Button>
          </div>
        )}
      </div>

      {error && <div className="form-error" style={{ marginTop: 8 }}>{error}</div>}

      {/* Delete confirmation inline */}
      {confirmDelete && (
        <div className="confirm-content" style={{ marginTop: 10, background: 'var(--surface)', border: '1px solid var(--line)', borderRadius: 8, padding: '12px 14px' }}>
          <p style={{ margin: '0 0 10px', fontSize: 13 }}>Remove this profile photo? This cannot be undone.</p>
          <div style={{ display: 'flex', gap: 8 }}>
            <Button type="button" variant="secondary" onClick={() => setConfirmDelete(false)} disabled={deleteMutation.isPending}>Cancel</Button>
            <Button type="button" variant="danger" loading={deleteMutation.isPending} onClick={() => deleteMutation.mutate()}>Remove photo</Button>
          </div>
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// EmployeeEditor modal
// ---------------------------------------------------------------------------
function EmployeeEditor({ employee, departments, positions, onClose }) {
  const queryClient = useQueryClient()
  const editing = Boolean(employee)
  const [currentEmployee, setCurrentEmployee] = useState(employee)
  const [values, setValues] = useState(employee ? {
    employee_code: employee.employee_code, first_name: employee.first_name, last_name: employee.last_name, email: employee.email,
    phone: employee.phone || '', sex: employee.sex || '', national_id: employee.national_id || '', incoming_org: employee.incoming_org || '', department_id: String(employee.department_id), position_id: employee.position_id ? String(employee.position_id) : '',
    hired_on: employee.hired_on || '', terminated_on: employee.terminated_on || '', active: employee.active,
  } : emptyForm)
  const [error, setError] = useState('')
  const set = (key, value) => setValues((current) => ({ ...current, [key]: value }))
  const mutation = useMutation({
    mutationFn: () => {
      const problem = validate(values)
      if (problem) throw new Error(problem)
      const payload = toPayload(values)
      return editing ? employeesApi.update(employee.id, payload) : employeesApi.create(payload)
    },
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['employees'] }); queryClient.invalidateQueries({ queryKey: ['admin', 'Employees'] }); onClose() },
    onError: (nextError) => setError(getErrorMessage(nextError).replace('Request failed with status code 409', 'This employee code or email is already in use.')),
  })
  return (
    <Modal open title={editing ? 'Edit employee' : 'Register employee'} onClose={onClose}>
      <form className="form-grid" onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}>
        {editing && (
          <div className="full-span" style={{ marginBottom: 4 }}>
            <span style={{ fontSize: 12, color: 'var(--muted)', display: 'block', marginBottom: 6 }}>Profile photo</span>
            <ProfilePhotoManager
              employee={currentEmployee}
              onPhotoChanged={(updated) => setCurrentEmployee(updated)}
            />
          </div>
        )}
        <label>Employee code<input autoFocus required maxLength={30} value={values.employee_code} onChange={(e) => set('employee_code', e.target.value.replace(/\s/g, ''))} placeholder="e.g. EMP-001" /></label>
        <label>Email<input type="email" required value={values.email} onChange={(e) => set('email', e.target.value)} placeholder="name@company.com" /></label>
        <label>First name<input required maxLength={100} value={values.first_name} onChange={(e) => set('first_name', e.target.value)} /></label>
        <label>Last name<input required maxLength={100} value={values.last_name} onChange={(e) => set('last_name', e.target.value)} /></label>
        <label>Phone<input type="tel" maxLength={20} value={values.phone} onChange={(e) => set('phone', e.target.value)} placeholder="Optional · 10–20 characters" /></label>
        <label>Sex<select value={values.sex} onChange={(e) => set('sex', e.target.value)}><option value="">Not specified</option>{SEX_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <label>National ID<input maxLength={30} value={values.national_id} onChange={(e) => set('national_id', e.target.value.replace(/\s/g, ''))} placeholder="Optional" autoComplete="off" /></label>
        <label className="full-span">Incoming organization<input maxLength={200} value={values.incoming_org} onChange={(e) => set('incoming_org', e.target.value)} placeholder="Organization the employee is coming from (optional)" /></label>
        <label>Hire date<input type="date" value={values.hired_on} onChange={(e) => set('hired_on', e.target.value)} /></label>
        <label>Department<select required value={values.department_id} onChange={(e) => set('department_id', e.target.value)}><option value="">Select department</option>{departments.filter((d) => d.active || String(d.id) === values.department_id).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
        <label>Position<select value={values.position_id} onChange={(e) => set('position_id', e.target.value)}><option value="">No position</option>{positions.map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}</select></label>
        {editing && <>
          <label>Termination date<input type="date" min={values.hired_on || undefined} value={values.terminated_on} onChange={(e) => set('terminated_on', e.target.value)} /></label>
          <label className="check-label"><input type="checkbox" checked={values.active} onChange={(e) => set('active', e.target.checked)} /> Active employee</label>
        </>}
        {error && <div className="form-error full-span">{error}</div>}
        <div className="modal-actions"><Button type="button" variant="ghost" onClick={onClose}>Cancel</Button><Button loading={mutation.isPending}>{editing ? 'Save changes' : 'Register employee'}</Button></div>
      </form>
    </Modal>
  )
}

// ---------------------------------------------------------------------------
// EmployeesPage
// ---------------------------------------------------------------------------
export default function EmployeesPage() {
  const [search, setSearch] = useState('')
  const [includeInactive, setIncludeInactive] = useState(false)
  const [editor, setEditor] = useState(null)
  const queryClient = useQueryClient()
  const employees = useQuery({ queryKey: ['employees', includeInactive], queryFn: () => employeesApi.list({ include_inactive: includeInactive }) })
  const departments = useQuery({ queryKey: ['departments'], queryFn: employeesApi.departments })
  const positions = useQuery({ queryKey: ['positions'], queryFn: employeesApi.positions })
  const deactivate = useMutation({ mutationFn: employeesApi.deactivate, onSuccess: () => queryClient.invalidateQueries({ queryKey: ['employees'] }) })
  const rows = employees.data?.filter((e) => `${e.employee_code} ${e.full_name} ${e.email}`.toLowerCase().includes(search.toLowerCase())) ?? []

  return (
    <div>
      <PageHeader eyebrow="People" title="Employees" description="Manage your workforce and their attendance identity." action={<Button onClick={() => setEditor({})} disabled={!departments.data}><Plus size={17} />Add employee</Button>} />
      <Card>
        <div className="toolbar"><SearchBox value={search} onChange={setSearch} placeholder="Search by name, code, or email" /><label className="check-label"><input type="checkbox" checked={includeInactive} onChange={(e) => setIncludeInactive(e.target.checked)} /> Include inactive</label></div>
        {deactivate.isError && <div className="form-error">{getErrorMessage(deactivate.error)}</div>}
        {employees.isError ? <ErrorState error={employees.error} onRetry={employees.refetch} /> : employees.isLoading ? <div className="table-loading large" /> : rows.length ? (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Employee</th><th>Department</th><th>Position</th><th>Contact</th><th>Hired</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>
                {rows.map((employee) => (
                  <tr key={employee.id}>
                    <td>
                      <div className="person-cell">
                        <EmployeeAvatar employee={employee} size={34} />
                        <div>
                          <strong>{employee.full_name}</strong>
                          <span>{employee.employee_code}{employee.sex ? ` · ${employee.sex === 'male' ? 'M' : 'F'}` : ''}</span>
                        </div>
                      </div>
                    </td>
                    <td>{employee.department?.name || '—'}{employee.incoming_org && <span className="table-subtext">From: {employee.incoming_org}</span>}</td>
                    <td>{employee.position?.title || '—'}</td>
                    <td><span className="contact-line"><Mail size={14} />{employee.email}</span>{employee.phone && <span className="contact-line"><Phone size={14} />{employee.phone}</span>}</td>
                    <td>{employee.hired_on || '—'}</td>
                    <td><StatusBadge value={employee.active ? 'active' : 'inactive'} /></td>
                    <td>
                      <div className="table-actions">
                        <Button variant="ghost" onClick={() => setEditor(employee)}><Edit3 size={15} />Edit</Button>
                        <Button variant="ghost" disabled={!employee.active || deactivate.isPending} onClick={() => window.confirm(`Deactivate ${employee.full_name}?`) && deactivate.mutate(employee.id)}><UserX size={15} />Deactivate</Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <EmptyState title="No employees found" description="Try changing your search or add your first employee." />}
      </Card>
      {editor && <EmployeeEditor employee={editor.id ? editor : null} departments={departments.data || []} positions={positions.data || []} onClose={() => setEditor(null)} />}
    </div>
  )
}
