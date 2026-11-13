import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Camera, CheckCircle2, FileCheck2, Send, Trash2 } from 'lucide-react'
import CameraCapture from '../components/CameraCapture'
import { adminApi, getErrorMessage, workflowApi } from '../api/client'
import { Button, Card, EmptyState, ErrorState, PageHeader, SearchBox } from '../components/ui'
import { useAuthStore } from '../store/authStore'
import { dataUrlToFile } from '../utils/media'

const POLICY_VERSION = 'face-enrollment-v1'
const DEFAULT_FACE_SETTINGS = { min: 3, target: 5, max: 10 }

function friendlyError(error) {
  return getErrorMessage(error)
}

export default function FaceRegistrationPage() {
  const user = useAuthStore((state) => state.user)
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [employee, setEmployee] = useState(null)
  const [consent, setConsent] = useState(false)
  const [cameraOpen, setCameraOpen] = useState(false)
  const [photos, setPhotos] = useState([])
  const [session, setSession] = useState(null)
  const [error, setError] = useState('')
  const { data: employees = [], isLoading, error: employeeError, refetch } = useQuery({ queryKey: ['admin', 'Employees'], queryFn: () => adminApi.employees({ include_inactive: false }), enabled: Boolean(user?.is_superuser) })
  const { data: settings = [] } = useQuery({ queryKey: ['admin', 'Settings'], queryFn: adminApi.settings, enabled: Boolean(user?.is_superuser) })
  const { data: sessions = [] } = useQuery({ queryKey: ['enrollment', employee?.id], queryFn: () => workflowApi.enrollmentSessions({ employee_id: employee.id }), enabled: Boolean(employee) })
  const filtered = useMemo(() => employees.filter((item) => `${item.full_name} ${item.employee_code}`.toLowerCase().includes(search.toLowerCase())), [employees, search])
  const faceSettings = useMemo(() => ({
    min: Number(settings.find((item) => item.key === 'face.enroll_min_templates')?.value ?? DEFAULT_FACE_SETTINGS.min),
    target: Number(settings.find((item) => item.key === 'face.enroll_target_templates')?.value ?? DEFAULT_FACE_SETTINGS.target),
    max: Number(settings.find((item) => item.key === 'face.enroll_max_templates')?.value ?? DEFAULT_FACE_SETTINGS.max),
  }), [settings])
  const recordConsent = useMutation({ mutationFn: () => workflowApi.recordConsent({ employee_id: employee.id, consent_type: 'biometric_face', policy_version: POLICY_VERSION }), onError: (nextError) => setError(friendlyError(nextError)) })
  const start = useMutation({ mutationFn: () => workflowApi.startEnrollment(employee.id), onSuccess: (nextSession) => { setSession(nextSession); setError('') }, onError: (nextError) => setError(friendlyError(nextError)) })
  const upload = useMutation({ mutationFn: () => workflowApi.uploadEnrollmentPhotos(session.id, photos.map((photo, index) => dataUrlToFile(photo, `employee-${employee.id}-${index + 1}.jpg`))), onSuccess: (nextSession) => { setSession(nextSession); setPhotos([]); setCameraOpen(false); queryClient.invalidateQueries({ queryKey: ['enrollment', employee.id] }) }, onError: (nextError) => setError(friendlyError(nextError)) })
  const submit = useMutation({ mutationFn: () => workflowApi.submitEnrollment(session.id), onSuccess: (nextSession) => { setSession(nextSession); queryClient.invalidateQueries({ queryKey: ['enrollment', employee.id] }) }, onError: (nextError) => setError(friendlyError(nextError)) })
  const review = useMutation({ mutationFn: (enrollmentSession) => workflowApi.reviewEnrollment(enrollmentSession.id, { approved: true }), onSuccess: (nextSession) => { setSession(nextSession); setError(''); queryClient.invalidateQueries({ queryKey: ['enrollment', employee.id] }) }, onError: (nextError) => setError(friendlyError(nextError)) })
  const chooseEmployee = (nextEmployee) => { setEmployee(nextEmployee); setSession(null); setPhotos([]); setConsent(false); setError('') }
  const begin = async () => {
    if (!employee || !consent) return setError('Select an active employee and confirm informed biometric consent before continuing.')
    setError('')
    await recordConsent.mutateAsync()
    start.mutate()
  }
  const capture = (image) => {
    if (photos.length >= faceSettings.max) return setError(`You can capture up to ${faceSettings.max} photos per enrollment session.`)
    setPhotos((current) => [...current, image])
  }
  const reset = () => { setEmployee(null); setConsent(false); setSession(null); setPhotos([]); setCameraOpen(false); setError('') }
  const capturedCount = session?.captured_count || 0
  const isPending = session?.status === 'pending_review'
  const isApproved = session?.status === 'approved'
  if (!user?.is_superuser) return <Card><EmptyState title="Administrator access required" description="Face registration is restricted to superusers." /></Card>
  return <>
    <PageHeader eyebrow="EMPLOYEE ATTENDANCE" title="Face Registration" description="Capture consented face templates for attendance identification." action={employee && <Button variant="secondary" onClick={reset}>Start another enrollment</Button>} />
    <div className="enrollment-layout">
      <Card><div className="card-heading"><div><h2>1. Select employee</h2><p className="muted">Only active employees are available for registration.</p></div></div><SearchBox value={search} onChange={setSearch} placeholder="Search name or employee code…" />{isLoading ? <div className="table-loading" /> : employeeError ? <ErrorState error={employeeError} onRetry={refetch} /> : <div className="employee-picker">{filtered.map((item) => <button type="button" className={`employee-option ${employee?.id === item.id ? 'selected' : ''}`} key={item.id} onClick={() => chooseEmployee(item)}><strong>{item.full_name}</strong><span>{item.employee_code} · {item.department?.name || 'No department'}{item.position?.title ? ` · ${item.position.title}` : ''}</span></button>)}{!filtered.length && <EmptyState title="No employees found" description="Try a different search term." />}</div>}</Card>
      <Card><div className="card-heading"><div><h2>2. Consent and enrollment</h2><p className="muted">Biometric processing requires an active employee consent record.</p></div><FileCheck2 size={22} className="muted" /></div>{employee ? <><div className="selected-employee"><strong>{employee.full_name}</strong><span>{employee.employee_code}</span></div><label className="consent-box"><input type="checkbox" checked={consent} disabled={Boolean(session)} onChange={(event) => setConsent(event.target.checked)} /><span>I confirm that {employee.full_name} has provided informed consent for biometric face processing for attendance identification.</span></label>{!session && <Button onClick={begin} loading={recordConsent.isPending || start.isPending} disabled={!consent}><CheckCircle2 size={17} />Record consent and start</Button>}{session && <div className="enrollment-status"><span className={`status status-${session.status}`}>{session.status.replaceAll('_', ' ')}</span><span className="muted">Session #{session.id}</span></div>}</> : <EmptyState title="Choose an employee first" description="The consent and capture steps will appear here." />}</Card>
    </div>
    {employee && session && <Card className="capture-card"><div className="card-heading"><div><h2>3. Guided photo capture</h2><p className="muted">Use varied, natural poses with even lighting. The backend performs face detection and quality checks.</p></div><strong>Captured {capturedCount} of {faceSettings.target} recommended</strong></div>{!isPending && !isApproved && <><div className="capture-progress"><span style={{ width: `${Math.min(100, (capturedCount / faceSettings.target) * 100)}%` }} /></div>{cameraOpen ? <CameraCapture open onCapture={capture} onClose={() => setCameraOpen(false)} disabled={photos.length >= faceSettings.max} /> : <Button onClick={() => setCameraOpen(true)} disabled={capturedCount + photos.length >= faceSettings.max}><Camera size={17} />Start camera</Button>}<div className="photo-grid">{photos.map((photo, index) => <div className="photo-thumb" key={photo}><img src={photo} alt={`Capture ${index + 1}`} /><button type="button" className="icon-btn" onClick={() => setPhotos((current) => current.filter((_, photoIndex) => photoIndex !== index))} aria-label={`Remove capture ${index + 1}`}><Trash2 size={15} /></button></div>)}</div>{photos.length > 0 && <Button onClick={() => { setError(''); upload.mutate() }} loading={upload.isPending}><Send size={16} />Send photos for backend review</Button>}{capturedCount >= faceSettings.min && photos.length === 0 && <Button onClick={() => { setError(''); submit.mutate() }} loading={submit.isPending}><Send size={16} />Submit for review</Button>}</>}</Card>}
    {error && <div className="form-error enrollment-error">{error}</div>}
    {session && (isPending || isApproved) && <Card className="enrollment-result"><CheckCircle2 size={30} className={isApproved ? 'text-success' : 'text-warning'} /><div><h2>Enrollment {isApproved ? 'approved' : 'submitted for review'}</h2><p className="muted">{employee.full_name} · {employee.employee_code} · {capturedCount} accepted templates</p>{isPending && <p className="muted">Approve this session before the employee can check in.</p>}</div>{isPending && <Button onClick={() => review.mutate(session)} loading={review.isPending}><CheckCircle2 size={16} />Approve enrollment</Button>}</Card>}
    {employee && sessions.length > 0 && <Card><div className="card-heading"><h2>Enrollment history</h2><span className="muted">{sessions.length} session{sessions.length === 1 ? '' : 's'}</span></div><div className="table-wrap"><table><thead><tr><th>Session</th><th>Status</th><th>Captured</th><th>Created</th><th>Action</th></tr></thead><tbody>{sessions.map((item) => <tr key={item.id}><td>#{item.id}</td><td><span className={`status status-${item.status}`}>{item.status.replaceAll('_', ' ')}</span></td><td>{item.captured_count}</td><td>{new Date(item.created_at).toLocaleString()}</td><td>{item.status === 'pending_review' && <Button variant="ghost" onClick={() => { setSession(item); setError('') }}><CheckCircle2 size={15} />Review</Button>}</td></tr>)}</tbody></table></div></Card>}
  </>
}
