# Attendly frontend

React + Vite dashboard for the FastAPI face attendance service.

## Run locally

```bash
npm install
npm run dev
```

The API defaults to `http://127.0.0.1:8000`. Set `VITE_API_URL` in a `.env` file
to point the dashboard at another backend:

```bash
VITE_API_URL=http://localhost:8000
```

The dashboard includes employee enrollment/editing/deactivation, multipart face
uploads and re-enrollment, face-based check-in/check-out, and date-filtered
attendance reporting.
