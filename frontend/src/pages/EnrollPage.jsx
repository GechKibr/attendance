import React, { useState, useRef } from 'react';
import Webcam from 'react-webcam';
import './EnrollPage.css';

const cameraConstraints = { width: 1280, height: 720, facingMode: 'user' };

function dataUrlToBlob(dataUrl) {
  const [header, encoded] = dataUrl.split(',');
  const mime = header.match(/:(.*?);/)?.[1] || 'image/jpeg';
  const binary = atob(encoded);
  const bytes = Uint8Array.from(binary, (character) => character.charCodeAt(0));
  return new Blob([bytes], { type: mime });
}

export default function EnrollPage() {
  const webcamRef = useRef(null);
  const [formData, setFormData] = useState({
    employee_code: '',
    full_name: '',
    department: '',
    email: ''
  });
  const [capturedPhotos, setCapturedPhotos] = useState([]);
  const [status, setStatus] = useState({ message: '', error: false });
  const [loading, setLoading] = useState(false);

  const handleInputChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const capturePhoto = () => {
    if (capturedPhotos.length >= 7) {
      alert("You can capture a maximum of 7 photos.");
      return;
    }

    const screenshot = webcamRef.current?.getScreenshot();
    if (!screenshot) {
      setStatus({ message: 'The camera is not ready. Please wait and try again.', error: true });
      return;
    }
    setCapturedPhotos((prev) => [...prev, screenshot]);
  };

  const removePhoto = (index) => {
    setCapturedPhotos(capturedPhotos.filter((_, i) => i !== index));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (capturedPhotos.length < 4) {
      setStatus({ message: "Please capture at least 4 photos for accurate face embedding.", error: true });
      return;
    }

    setLoading(true);
    setStatus({ message: "Enrolling employee and generating face template...", error: false });

    const data = new FormData();
    data.append("employee_code", formData.employee_code);
    data.append("full_name", formData.full_name);
    data.append("department", formData.department);
    data.append("email", formData.email);

    capturedPhotos.forEach((photo, index) => {
      data.append("photos", dataUrlToBlob(photo), `photo_${index + 1}.jpg`);
    });

    try {
      const response = await fetch('http://127.0.0.1:8000/api/v1/employees', {
        method: 'POST',
        body: data,
      });

      const result = await response.json();

      if (response.ok) {
        setStatus({ message: "Success! " + result.message, error: false });
        setFormData({ employee_code: '', full_name: '', department: '', email: '' });
        setCapturedPhotos([]);
      } else {
        setStatus({ message: "Error: " + (result.detail || JSON.stringify(result)), error: true });
      }
    } catch (err) {
      setStatus({ message: "Network error: " + err.message, error: true });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="enroll-container">
      <h2>Admin Portal: Employee Enrollment</h2>
      <p className="subtitle">Capture 3–5 clear photos of the employee to build their face template[cite: 1].</p>
      <form onSubmit={handleSubmit} className="enroll-form">
        <div className="form-group"><label>Employee Code</label><input type="text" name="employee_code" value={formData.employee_code} onChange={handleInputChange} required /></div>
        <div className="form-group"><label>Full Name</label><input type="text" name="full_name" value={formData.full_name} onChange={handleInputChange} required /></div>
        <div className="form-group"><label>Department</label><input type="text" name="department" value={formData.department} onChange={handleInputChange} required /></div>
        <div className="form-group"><label>Email Address</label><input type="email" name="email" value={formData.email} onChange={handleInputChange} required /></div>
        <div className="camera-section"><label>Live Camera Stream</label><div className="webcam-frame"><Webcam ref={webcamRef} audio={false} mirrored screenshotFormat="image/jpeg" screenshotQuality={0.95} videoConstraints={cameraConstraints} className="webcam-view" onUserMediaError={(error) => setStatus({ message: `Camera access denied or unavailable: ${error.message || 'permission was denied'}`, error: true })} /></div><p className="camera-hint">Keep one face centered in the guide, then capture 3–5 angles.</p><button type="button" onClick={capturePhoto} className="btn-capture">📸 Capture Photo ({capturedPhotos.length}/5)</button></div>
        <div className="preview-container">{capturedPhotos.map((photo, index) => <div key={index} className="thumb-wrapper"><img src={photo} alt={`Capture ${index + 1}`} className="thumb" /><button type="button" onClick={() => removePhoto(index)} className="btn-remove">×</button></div>)}</div>
        {status.message && <div className={`status-msg ${status.error ? 'error' : 'success'}`}>{status.message}</div>}
        <button type="submit" disabled={loading} className="btn-submit">{loading ? "Processing..." : "Complete Enrollment"}</button>
      </form>
    </div>
  );
}
