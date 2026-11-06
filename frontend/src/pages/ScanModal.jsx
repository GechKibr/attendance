import { Camera, X } from 'lucide-react'
import { useRef, useState } from 'react'
import Webcam from 'react-webcam'
import api from '../api'

const cameraConstraints = { width: 1280, height: 720, facingMode: 'user' }

function dataUrlToBlob(dataUrl) {
  const [header, encoded] = dataUrl.split(',')
  const mime = header.match(/:(.*?);/)?.[1] || 'image/jpeg'
  const binary = atob(encoded)
  return new Blob([Uint8Array.from(binary, (character) => character.charCodeAt(0))], { type: mime })
}

export default function ScanModal({ action, onClose, onResult, onError }) {
  const webcamRef = useRef(null); const [photo, setPhoto] = useState(null); const [busy, setBusy] = useState(false); const [cameraError, setCameraError] = useState('')
  const capture = () => { const screenshot = webcamRef.current?.getScreenshot(); if (screenshot) setPhoto(screenshot); else setCameraError('The camera is not ready. Please allow camera access and try again.') }
  const submit = async (event) => { event.preventDefault(); if (!photo) { setCameraError('Capture a face photo before continuing.'); return } setBusy(true); const data = new FormData(); data.append('photo', dataUrlToBlob(photo), 'attendance-scan.jpg'); try { const { data: result } = await api.post(`/api/attendance/${action}`, data); onResult(result.message) } catch (error) { onError(error); setBusy(false) } }
  return <div className="modal-backdrop"><div className="modal scan-modal"><div className="modal-head"><div><p className="eyebrow">FACE RECOGNITION</p><h2>{action === 'check-in' ? 'Check in employee' : 'Check out employee'}</h2></div><button className="close-button" onClick={onClose}><X size={19} /></button></div><form onSubmit={submit}><div className="scan-camera"><Webcam ref={webcamRef} audio={false} mirrored screenshotFormat="image/jpeg" screenshotQuality={0.95} videoConstraints={cameraConstraints} className="scan-webcam" onUserMediaError={(error) => setCameraError(`Camera access failed: ${error.message || 'permission was denied'}`)} /><div className="face-guide" /></div>{photo && <div className="scan-preview"><img src={photo} alt="Captured attendance face" /><button type="button" className="button ghost" onClick={() => setPhoto(null)}>Retake photo</button></div>}{cameraError && <p className="camera-error">{cameraError}</p>}<button type="button" className="button secondary capture-scan" onClick={capture}><Camera size={17} /> {photo ? 'Capture again' : 'Capture face'}</button><div className="modal-footer"><button type="button" className="button ghost" onClick={onClose}>Cancel</button><button className="button primary" disabled={busy || !photo}>{busy ? 'Recognizing...' : `Record ${action}`}</button></div></form></div></div>
}
