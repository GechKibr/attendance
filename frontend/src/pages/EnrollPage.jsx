import React, { useState, useRef, useEffect } from 'react';
import './EnrollPage.css'; // Optional: for custom styling

export default function EnrollPage() {
  const videoRef = useRef(null);
  const [formData, setFormData] = useState({
    employee_code: '',
    full_name: '',
    department: '',
    email: ''
  });
  const [capturedPhotos, setCapturedPhotos] = useState([]);
  const [status, setStatus] = useState({ message: '', error: false });
  const [loading, setLoading] = useState(false);

  // Start webcam on component mount
  useEffect(() => {
    async function setupCamera() {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ video: true });
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
      } catch (err) {
        setStatus({ message: "Camera access denied or unavailable: " + err.message, error: true });
      }
    }
    setupCamera();

    // Cleanup: stop camera stream on unmount
    return () => {
      if (videoRef.current && videoRef.current.srcObject) {
        const tracks = videoRef.current.srcObject.getTracks();
        tracks.forEach(track => track.stop());
      }
    };
  }, []);

  // Handle text input changes
  const handleInputChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  // Capture a frame from the video stream
  const capturePhoto = () => {
    if (capturedPhotos.length >= 5) {
      alert("You can capture a maximum of 5 photos.");
      return;
    }

    const video = videoRef.current;
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    canvas.toBlob((blob) => {
      setCapturedPhotos((prev) => [...prev, blob]);
    }, 'image/jpeg', 0.95);
  };

  // Remove a captured photo preview
  const removePhoto = (index) => {
    setCapturedPhotos(capturedPhotos.filter((_, i) => i !== index));
  };

  // Submit form data and photo blobs to FastAPI
  const handleSubmit = async (e) => {
    e.preventDefault();
    if (capturedPhotos.length < 3) {
      setStatus({ message: "Please capture at least 3 photos for accurate face embedding.", error: true });
      return;
    }

    setLoading(true);
    setStatus({ message: "Enrolling employee and generating face template...", error: false });

    const data = new FormData();
    data.append("employee_code", formData.employee_code);
    data.append("full_name", formData.full_name);
    data.append("department", formData.department);
    data.append("email", formData.email);

    capturedPhotos.forEach((blob, index) => {
      data.append("photos", blob, `photo_${index + 1}.jpg`);
    });

    try {
      const response = await fetch('http://127.0.0.1:8000/api/employees', {
        method: 'POST',
        body: data,
      });

      const result = await response.json();

      if (response.ok) {
        setStatus({ message: "Success! " + result.message, error: false });
        // Reset form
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
        <div className="form-group">
          <label>Employee Code</label>
          <input 
            type="text" 
            name="employee_code" 
            value={formData.employee_code} 
            onChange={handleInputChange} 
            required 
          />
        </div>

        <div className="form-group">
          <label>Full Name</label>
          <input 
            type="text" 
            name="full_name" 
            value={formData.full_name} 
            onChange={handleInputChange} 
            required 
          />
        </div>

        <div className="form-group">
          <label>Department</label>
          <input 
            type="text" 
            name="department" 
            value={formData.department} 
            onChange={handleInputChange} 
            required 
          />
        </div>

        <div className="form-group">
          <label>Email Address</label>
          <input 
            type="email" 
            name="email" 
            value={formData.email} 
            onChange={handleInputChange} 
            required 
          />
        </div>

        <div className="camera-section">
          <label>Live Camera Stream</label>
          <video ref={videoRef} autoPlay playsInline muted className="webcam-view" />
          <button type="button" onClick={capturePhoto} className="btn-capture">
            📸 Capture Photo ({capturedPhotos.length}/5)
          </button>
        </div>

        <div className="preview-container">
          {capturedPhotos.map((blob, index) => (
            <div key={index} className="thumb-wrapper">
              <img src={URL.createObjectURL(blob)} alt={`Capture ${index + 1}`} className="thumb" />
              <button type="button" onClick={() => removePhoto(index)} className="btn-remove">×</button>
            </div>
          ))}
        </div>

        {status.message && (
          <div className={`status-msg ${status.error ? 'error' : 'success'}`}>
            {status.message}
          </div>
        )}

        <button type="submit" disabled={loading} className="btn-submit">
          {loading ? "Processing..." : "Complete Enrollment"}
        </button>
      </form>
    </div>
  );
}