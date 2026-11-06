Face Attendance System
Built with a FastAPI backend, PostgreSQL database, React/Vite frontend, and OpenCV deep learning models (YuNet for face detection and SFace for recognition).

🏗️ Tech Stack & Architecture
Backend: Python 3.12+, FastAPI, SQLAlchemy, PostgreSQL (psycopg), OpenCV (cv2), NumPy, python-dotenv

Frontend: React, Vite, HTML5 Canvas (Webcam Capture)

ML Pipeline:

Face Detection: face_detection_yunet_2023mar.onnx

Face Recognition: face_recognition_sface_2021dec.onnx (Cosine distance matching threshold: 0.363)


⚙️ Backend Setup & Installation
1. Prerequisites
Python 3.12+ installed.

uv package manager installed.

PostgreSQL server running locally or remotely.

2. Database Configuration
Log into your PostgreSQL shell and create the database and grant permissions to your user:

SQL
CREATE DATABASE face_attendance;
\c face_attendance;
GRANT ALL ON SCHEMA public TO postgres;
GRANT USAGE ON SCHEMA public TO postgres;
GRANT CREATE ON SCHEMA public TO postgres;
3. Clone & Environment Setup
Navigate to the backend folder, create a .env file, and configure your settings:

Bash
cd backend
Create a .env file in backend/.env:

Code snippet
DATABASE_URL=postgresql+psycopg://postgres:your_password@localhost:5432/face_attendance
BACKEND_CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
4. Install Dependencies & Run
Install project dependencies using uv and start the FastAPI development server:

Bash
# Install dependencies
uv sync

# Run FastAPI server with auto-reload
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
API Documentation: Open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) in your browser (bundled offline for local environments).

💻 Frontend Setup & Installation
1. Prerequisites
Node.js (v18+ recommended) and npm.

2. Install Dependencies
Navigate to the frontend directory and install the packages:

Bash
cd frontend
npm install
3. Run Development Server
Start the Vite development server:

Bash
npm run dev
Frontend Portal: Open the local URL provided in your terminal (usually http://localhost:5173).

🧪 Testing & Verification


Test via Web UI
Ensure both the backend (uvicorn) and frontend (npm run dev) are running.

Open http://localhost:5173 in your browser.

Fill out employee details (Code, Name, Department, Email).

Use the live webcam stream to capture 3–5 clear photos at slight angles.
