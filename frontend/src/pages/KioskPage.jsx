import { useEffect, useRef, useState } from 'react'
import Webcam from 'react-webcam'
import { Camera, CheckCircle2, Clock3, RefreshCw, ShieldAlert, Sun, Sunset, WifiOff } from 'lucide-react'
import { api, attendanceApi, getErrorMessage } from '../api/client'
import { Button } from '../components/ui'
import { useQuery } from '@tanstack/react-query'

function toBase64(dataUrl) { return dataUrl?.split(',')[1] || '' }

function SessionIndicator({ sessionData }) {
  if (!sessionData) return null
  const isMorning = sessionData.session_type === 'morning'
  const label = isMorning ? 'Morning session' : 'Afternoon session'
  const Icon = isMorning ? Sun : Sunset
  const pillClass = sessionData.is_active ? sessionData.session_type : 'inactive'

  const fmtTime = (iso) => iso ? new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : ''

  return (
    <div className="kiosk-session">
      <div className={`kiosk-session-pill ${pillClass}`}>
        <Icon size={14} />
        {label}
        {sessionData.is_active && <span style={{ opacity: .7 }}>· In progress</span>}
        {!sessionData.is_active && <span style={{ opacity: .7 }}>· Upcoming</span>}
      </div>
      <span>
        {fmtTime(sessionData.start)} – {fmtTime(sessionData.end)}
      </span>
    </div>
  )
}

export default function KioskPage() {
  const webcam = useRef(null)
  const [cameraError, setCameraError] = useState('')
  const [state, setState] = useState('ready')
  const [result, setResult] = useState(null)
  const [now, setNow] = useState(() => new Date())

  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])

  const { data: currentSession } = useQuery({
    queryKey: ['current-session'],
    queryFn: () => attendanceApi.currentSession(),
    refetchInterval: 60_000,
    // Kiosk doesn't require auth so catch failures gracefully
    retry: false,
  })

  async function scan() {
    if (!navigator.onLine) return setState('offline')
    const image = webcam.current?.getScreenshot()
    if (!image) return setCameraError('Camera is not ready. Allow camera access and try again.')
    setState('processing')
    setResult(null)
    try {
      const response = await api.post('/kiosk/scan', { frames: [toBase64(image)] })
      setResult(response.data)
      setState(response.data.result === 'success' ? 'success' : 'error')
    } catch (error) {
      setResult({ message: getErrorMessage(error) })
      setState('error')
    }
  }

  const messages = {
    success: 'Attendance recorded',
    error: result?.message || 'We could not confirm this scan.',
    offline: 'Network unavailable',
    processing: 'Checking with the attendance service…',
    ready: 'Position your face inside the frame',
  }

  const successDetail = (() => {
    if (state !== 'success') return null
    const action = result?.action?.replace('_', ' ') || 'attendance'
    const session = result?.session_type ? ` · ${result.session_type} session` : ''
    return `Confirmed ${action} successfully${session}.`
  })()

  return (
    <div className="kiosk-page">
      <div className="kiosk-top">
        <div className="brand" style={{ padding: 0 }}>
          <div className="brand-mark">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
              <circle cx="9" cy="7" r="4" />
              <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
              <path d="M16 3.13a4 4 0 0 1 0 7.75" />
            </svg>
          </div>
          <span className="brand-name">M-attendance</span>
        </div>
        <div className="kiosk-clock">
          <Clock3 size={18} />
          {now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          <small>{now.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}</small>
        </div>
        <div className={`kiosk-network ${navigator.onLine ? '' : 'offline'}`}>
          {navigator.onLine ? 'Online' : 'Offline'}
        </div>
      </div>

      <div className="kiosk-content">
        <div className={`camera-frame ${state}`}>
          <Webcam
            ref={webcam}
            audio={false}
            screenshotFormat="image/jpeg"
            videoConstraints={{ facingMode: 'user', width: 1280, height: 720 }}
            onUserMediaError={() =>
              setCameraError('Camera permission was denied or the camera is unavailable.')
            }
          />
          <div className="camera-guide" />
          <div className="camera-corner top-left" />
          <div className="camera-corner top-right" />
          <div className="camera-corner bottom-left" />
          <div className="camera-corner bottom-right" />
        </div>

        <div className="kiosk-copy">
          <p className="eyebrow">KIOSK CHECK-IN</p>
          <h1>{messages[state]}</h1>
          <p>
            {cameraError || (
              state === 'success'
                ? successDetail
                : 'Look directly at the camera. The backend will securely verify your attendance.'
            )}
          </p>
          {state === 'success' && <CheckCircle2 className="kiosk-success" size={42} />}
          {state === 'offline' && <WifiOff size={42} className="kiosk-warning" />}
          {state === 'error' && <ShieldAlert size={42} className="kiosk-warning" />}
          <Button
            onClick={
              state === 'success' || state === 'error' || state === 'offline'
                ? () => { setState('ready'); setResult(null) }
                : scan
            }
            loading={state === 'processing'}
          >
            {state === 'ready'
              ? <><Camera size={19} />Scan attendance</>
              : <><RefreshCw size={18} />Try again</>}
          </Button>
          <small className="kiosk-note">Nothing is queued or marked successful while offline.</small>

          {/* Session indicator */}
          <SessionIndicator sessionData={currentSession} />
        </div>
      </div>
    </div>
  )
}
