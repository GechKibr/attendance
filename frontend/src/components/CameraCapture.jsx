import { useEffect, useRef, useState } from 'react'
import Webcam from 'react-webcam'
import { Camera, CircleStop, RotateCcw } from 'lucide-react'
import { Button } from './ui'

export default function CameraCapture({ open, onCapture, onClose, disabled = false }) {
  const webcam = useRef(null)
  const [error, setError] = useState('')
  useEffect(() => () => {
    const stream = webcam.current?.video?.srcObject
    stream?.getTracks().forEach((track) => track.stop())
  }, [])
  if (!open) return null
  const capture = () => {
    const image = webcam.current?.getScreenshot()
    if (!image) return setError('The camera is not ready yet. Try again.')
    setError('')
    onCapture(image)
  }
  return <div className="camera-capture">
    <div className="camera-preview"><Webcam ref={webcam} audio={false} screenshotFormat="image/jpeg" videoConstraints={{ facingMode: 'user', width: 1280, height: 720 }} onUserMediaError={() => setError('Camera permission was denied, no camera was found, or the camera is already in use.')} /><div className="camera-guide" /></div>
    {error && <div className="form-error">{error}</div>}
    <div className="camera-actions"><Button type="button" variant="secondary" onClick={onClose}><CircleStop size={16} />Stop camera</Button><Button type="button" loading={disabled} disabled={disabled} onClick={capture}><Camera size={16} />Capture photo</Button><Button type="button" variant="ghost" onClick={() => setError('')}><RotateCcw size={16} />Clear message</Button></div>
  </div>
}
