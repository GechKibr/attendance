import { Camera, X } from 'lucide-react'
import { useRef, useState } from 'react'
import Webcam from 'react-webcam'
import './EmployeeModal.css'

const emptyEmployee = { employee_code: '', full_name: '', department: '', email: '' }
const cameraConstraints = { width: 1280, height: 720, facingMode: 'user' }

function dataUrlToFile(dataUrl, index) {
  const [header, encoded] = dataUrl.split(',')
  const mime = header.match(/:(.*?);/)?.[1] || 'image/jpeg'
  const binary = atob(encoded)
  const bytes = Uint8Array.from(binary, (character) => character.charCodeAt(0))
  return new File([bytes], `employee-face-${index + 1}.jpg`, { type: mime })
}

export default function EmployeeModal({ modal, onClose, onSave }) {
  const webcamRef = useRef(null)
  const [form, setForm] = useState(
    modal.employee
      ? {
          employee_code: modal.employee.employee_code,
          full_name: modal.employee.full_name,
          department: modal.employee.department,
          email: modal.employee.email,
        }
      : emptyEmployee,
  )
  const [photos, setPhotos] = useState([])
  const [saving, setSaving] = useState(false)
  const [cameraError, setCameraError] = useState('')
  const [formError, setFormError] = useState('')

  const captureFace = () => {
    if (photos.length >= 7) {
      setFormError('Maximum 7 face photos are allowed.')
      return
    }
    const screenshot = webcamRef.current?.getScreenshot()
    if (!screenshot) {
      setFormError('Camera is not ready yet. Please wait and try again.')
      return
    }
    setPhotos((current) => [...current, screenshot])
    setFormError('')
  }

  const submit = async (event) => {
    event.preventDefault()
    if (modal.type === 'create' && photos.length < 4) {
      setFormError('Capture at least 4 face photos for new employee enrollment.')
      return
    }
    setSaving(true)
    try {
      await onSave(form, photos.map((photo, index) => dataUrlToFile(photo, index)), modal.employee?.id)
    } catch (error) {
      setSaving(false)
      alert(error.response?.data?.detail || error.message)
    }
  }

  return (
    <div className="modal-backdrop employee-modal-backdrop">
      <div className="modal employee-modal">
        <div className="modal-head">
          <div>
            <p className="eyebrow">{modal.type === 'create' ? 'NEW EMPLOYEE' : 'EMPLOYEE DETAILS'}</p>
            <h2>{modal.type === 'create' ? 'Add employee' : 'Edit employee'}</h2>
          </div>
          <button className="close-button" onClick={onClose}>
            <X size={19} />
          </button>
        </div>
        <form onSubmit={submit}>
          <div className="form-grid">
            <Field label="Employee code" name="employee_code" value={form.employee_code} onChange={setForm} required />
            <Field label="Full name" name="full_name" value={form.full_name} onChange={setForm} required />
            <Field label="Department" name="department" value={form.department} onChange={setForm} required />
            <Field label="Email address" name="email" type="email" value={form.email} onChange={setForm} required />
          </div>

          <section className="webcam-capture">
            <label className="upload-label">
              Face data {modal.type === 'edit' && <span>(optional when updating)</span>}
              <small>Capture 4–7 photos with different angles and expressions.</small>
            </label>
            <div className="modal-webcam-shell">
              <Webcam
                ref={webcamRef}
                audio={false}
                mirrored
                screenshotFormat="image/jpeg"
                screenshotQuality={0.95}
                videoConstraints={cameraConstraints}
                className="modal-webcam-view"
                onUserMediaError={(error) => setCameraError(`Camera access failed: ${error.message || 'permission denied'}`)}
              />
              <div className="modal-face-guide" />
            </div>
            {cameraError && <p className="camera-error">{cameraError}</p>}
            <button type="button" className="button secondary capture-face-button" onClick={captureFace}>
              <Camera size={16} /> Capture face ({photos.length}/7)
            </button>
            {!!photos.length && (
              <div className="captured-faces">
                {photos.map((photo, index) => (
                  <div className="captured-face-item" key={`${photo.slice(0, 20)}-${index}`}>
                    <img src={photo} alt={`Captured face ${index + 1}`} />
                    <button type="button" className="remove-face-button" onClick={() => setPhotos((current) => current.filter((_, itemIndex) => itemIndex !== index))}>
                      ×
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>

          {formError && <p className="camera-error form-error">{formError}</p>}
          <div className="modal-footer">
            <button type="button" className="button ghost" onClick={onClose}>
              Cancel
            </button>
            <button className="button primary" disabled={saving}>
              {saving ? 'Saving...' : modal.type === 'create' ? 'Enroll employee' : 'Save changes'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

function Field({ label, name, value, onChange, type = 'text', required }) {
  return (
    <label className="field">
      {label}
      <input type={type} value={value} required={required} onChange={(event) => onChange((current) => ({ ...current, [name]: event.target.value }))} />
    </label>
  )
}
