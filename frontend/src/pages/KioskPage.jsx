import { useEffect, useRef, useState } from 'react'
import Webcam from 'react-webcam'
import { Camera, CheckCircle2, Clock3, RefreshCw, ShieldAlert, WifiOff } from 'lucide-react'
import { api, getErrorMessage } from '../api/client'
import { Button } from '../components/ui'

function toBase64(dataUrl) { return dataUrl?.split(',')[1] || '' }

export default function KioskPage() {
  const webcam = useRef(null)
  const [cameraError, setCameraError] = useState('')
  const [state, setState] = useState('ready')
  const [result, setResult] = useState(null)
  const [now, setNow] = useState(() => new Date())
  useEffect(() => { const timer = setInterval(() => setNow(new Date()), 1000); return () => clearInterval(timer) }, [])
  async function scan() {
    if (!navigator.onLine) return setState('offline')
    const image = webcam.current?.getScreenshot()
    if (!image) return setCameraError('Camera is not ready. Allow camera access and try again.')
    setState('processing'); setResult(null)
    try {
      const response = await api.post('/kiosk/scan', { frames: [toBase64(image)] })
      setResult(response.data); setState(response.data.result === 'success' ? 'success' : 'error')
    } catch (error) { setResult({ message: getErrorMessage(error) }); setState('error') }
  }
  const messages = { success: 'Attendance recorded', error: result?.message || 'We could not confirm this scan.', offline: 'Network unavailable', processing: 'Checking with the attendance service…', ready: 'Position your face inside the frame' }
  return <div className="kiosk-page"><div className="kiosk-top"><div className="brand"><div className="brand-mark">M</div><span>M-attendance</span></div><div className="kiosk-clock"><Clock3 size={18} />{now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}<small>{now.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}</small></div><div className={`kiosk-network ${navigator.onLine ? '' : 'offline'}`}>{navigator.onLine ? 'Online' : 'Offline'}</div></div><div className="kiosk-content"><div className={`camera-frame ${state}`}><Webcam ref={webcam} audio={false} screenshotFormat="image/jpeg" videoConstraints={{ facingMode: 'user', width: 1280, height: 720 }} onUserMediaError={() => setCameraError('Camera permission was denied or the camera is unavailable.')} /><div className="camera-guide" /><div className="camera-corner top-left" /><div className="camera-corner top-right" /><div className="camera-corner bottom-left" /><div className="camera-corner bottom-right" /></div><div className="kiosk-copy"><p className="eyebrow">KIOSK CHECK-IN</p><h1>{messages[state]}</h1><p>{cameraError || (state === 'success' ? `Confirmed ${result?.action?.replace('_', ' ') || 'attendance'} successfully.` : 'Look directly at the camera. The backend will securely verify your attendance.')}</p>{state === 'success' && <CheckCircle2 className="kiosk-success" size={42} />}{state === 'offline' && <WifiOff size={42} className="kiosk-warning" />}{state === 'error' && <ShieldAlert size={42} className="kiosk-warning" />}<Button onClick={state === 'success' || state === 'error' || state === 'offline' ? () => { setState('ready'); setResult(null) } : scan} loading={state === 'processing'}>{state === 'ready' ? <><Camera size={19} />Scan attendance</> : <><RefreshCw size={18} />Try again</>}</Button><small className="kiosk-note">Nothing is queued or marked successful while offline.</small></div></div></div>
}
