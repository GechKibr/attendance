import { useMemo, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Camera, ShieldAlert, Sun, Sunset } from 'lucide-react'
import CameraCapture from '../components/CameraCapture'
import { adminApi, attendanceApi, getErrorMessage } from '../api/client'
import { Button, Card, EmptyState, PageHeader } from '../components/ui'
import { useAuthStore } from '../store/authStore'

const SESSION_ICONS = { morning: Sun, afternoon: Sunset }
const SESSION_LABELS = { morning: 'Morning', afternoon: 'Afternoon' }

export default function AttendanceScanPage({ action }) {
  const user = useAuthStore((state) => state.user)
  const [cameraOpen, setCameraOpen] = useState(false)
  const [frames, setFrames] = useState([])
  const [result, setResult] = useState(null)
  const label = action === 'check_in' ? 'Check-in' : 'Check-out'

  const { data: settings = [] } = useQuery({
    queryKey: ['admin', 'Settings'],
    queryFn: adminApi.settings,
    enabled: Boolean(user?.is_superuser),
  })
  const { data: employees = [] } = useQuery({
    queryKey: ['admin', 'Employees'],
    queryFn: () => adminApi.employees({ include_inactive: true }),
    enabled: Boolean(user?.is_superuser),
  })
  const { data: currentSession } = useQuery({
    queryKey: ['current-session'],
    queryFn: () => attendanceApi.currentSession(),
    refetchInterval: 60_000,
  })

  const requiredFrames = Number(settings.find((item) => item.key === 'face.confirm_frames')?.value || 3)
  const employee = useMemo(
    () => employees.find((item) => item.id === result?.employee_id),
    [employees, result],
  )

  const scan = useMutation({
    mutationFn: () =>
      attendanceApi.adminScan({
        frames: frames.map((frame) => frame.split(',')[1] || frame),
        action,
      }),
    onSuccess: (nextResult) => { setResult(nextResult); setFrames([]); setCameraOpen(false) },
  })

  if (!user?.is_superuser) {
    return (
      <Card>
        <EmptyState
          title="Administrator access required"
          description="Attendance scanning is restricted to superusers."
        />
      </Card>
    )
  }

  const capture = (image) => {
    if (frames.length < requiredFrames) setFrames((current) => [...current, image])
  }
  const reset = () => { setFrames([]); setResult(null); scan.reset() }

  const SessionIcon = currentSession ? SESSION_ICONS[currentSession.session_type] : null

  return (
    <>
      <PageHeader
        eyebrow="EMPLOYEE ATTENDANCE"
        title={`Attendance ${label}`}
        description={`Use the PC camera to identify an employee and record a backend-authoritative ${label.toLowerCase()}.`}
        action={<Button variant="secondary" onClick={reset}>Reset scan</Button>}
      />
      <Card className="scan-page">
        <div className="scan-heading">
          <div>
            <h2>{label} scan</h2>
            <p className="muted">
              Capture {requiredFrames} frames. YuNet, SFace, attendance rules, duplicate prevention,
              and status calculation run on the backend.
            </p>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 6 }}>
            <span className="status status-in-progress">{frames.length} / {requiredFrames} frames</span>
            {currentSession && SessionIcon && (
              <span className={`session-pill session-pill-${currentSession.session_type}`}>
                <SessionIcon size={11} />
                {SESSION_LABELS[currentSession.session_type]}
                {' · '}
                {currentSession.is_active ? 'In progress' : 'Upcoming'}
              </span>
            )}
          </div>
        </div>

        {cameraOpen ? (
          <CameraCapture
            open
            onCapture={capture}
            onClose={() => setCameraOpen(false)}
            disabled={frames.length >= requiredFrames}
          />
        ) : (
          <Button
            onClick={() => setCameraOpen(true)}
            disabled={frames.length >= requiredFrames}
          >
            <Camera size={17} />Open PC camera
          </Button>
        )}

        {frames.length >= requiredFrames && (
          <Button onClick={() => scan.mutate()} loading={scan.isPending}>
            <ShieldAlert size={17} />Submit {label.toLowerCase()}
          </Button>
        )}

        {scan.error && (
          <div className="form-error">{getErrorMessage(scan.error)}</div>
        )}

        {result && (
          <div className={`scan-result ${result.result === 'success' ? 'success' : 'failure'}`}>
            <strong>{result.result === 'success' ? `${label} recorded` : 'Scan rejected'}</strong>
            <span>
              {employee
                ? `${employee.full_name} · ${employee.employee_code}`
                : result.employee_id
                  ? `Employee #${result.employee_id}`
                  : ''}
            </span>
            {result.session_type && (
              <span>
                {SESSION_LABELS[result.session_type] || result.session_type} session
              </span>
            )}
            <span>{result.message || result.result.replaceAll('_', ' ')}</span>
            {result.record_id && <small>Attendance record #{result.record_id}</small>}
          </div>
        )}
      </Card>
    </>
  )
}
