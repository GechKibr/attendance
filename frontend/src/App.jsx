import React from 'react';
import EnrollPage from './pages/EnrollPage'; 
function App() {
  return (
    <div className="app-container">
      <header style={{ textAlign: 'center', padding: '10px 0', backgroundColor: '#343a40', color: '#fff' }}>
        <h2>Face Attendance System - Admin Portal</h2>
      </header>
      
      <main>
        {/* Render the Enrollment Page */}
        <EnrollPage />
      </main>
    </div>
  );
}

export default App;