import axios from 'axios'

const baseURL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api/v1')
  .replace(/\/+$/, '')

export const api = axios.create({ baseURL, timeout: 15000 })

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('attendance_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('attendance_token')
      if (!error.config?.url?.endsWith('/auth/logout')) {
        window.dispatchEvent(new Event('attendance:logout'))
      }
    }
    return Promise.reject(error)
  },
)

export const getErrorMessage = (error) =>
  error?.response?.data?.detail || error?.response?.data?.message || error?.message || 'Something went wrong.'

export const authApi = {
  login: (payload) => api.post('/auth/login', payload).then((r) => r.data),
  me: () => api.get('/auth/me').then((r) => r.data),
  logout: () => api.post('/auth/logout').then((r) => r.data),
}

export const employeesApi = {
  list: (params) => api.get('/employees', { params }).then((r) => r.data),
  get: (id) => api.get(`/employees/${id}`).then((r) => r.data),
  create: (payload) => api.post('/employees', payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/employees/${id}`, payload).then((r) => r.data),
  deactivate: (id) => api.post(`/employees/${id}/deactivate`).then((r) => r.data),
  departments: () => api.get('/departments').then((r) => r.data),
  positions: () => api.get('/positions').then((r) => r.data),
}

export const attendanceApi = {
  adminScan: (payload) => api.post('/attendance/admin/scan', payload).then((r) => r.data),
  records: (params) => api.get('/records', { params }).then((r) => r.data),
  record: (id) => api.get(`/records/${id}`).then((r) => r.data),
  events: (params) => api.get('/events', { params }).then((r) => r.data),
  corrections: (params) => api.get('/corrections', { params }).then((r) => r.data),
  reviewCorrection: (id, payload) => api.post(`/corrections/${id}/review`, payload).then((r) => r.data),
  dailyReport: (params) => api.get('/reports/daily', { params }).then((r) => r.data),
  dailySummary: (params) => api.get('/reports/daily/summary', { params }).then((r) => r.data),
}

export const adminApi = {
  notifications: (params) => api.get('/notifications', { params }).then((r) => r.data),
  unreadCount: () => api.get('/notifications/unread-count').then((r) => r.data),
  markRead: (id) => api.post(`/notifications/${id}/read`).then((r) => r.data),
  settings: () => api.get('/settings').then((r) => r.data),
  updateSetting: (key, value) => api.put(`/settings/${encodeURIComponent(key)}`, { value }).then((r) => r.data),
  devices: () => api.get('/devices').then((r) => r.data),
  reports: (params) => api.get('/reports/monthly', { params }).then((r) => r.data),
  audit: (params) => api.get('/audit/logs', { params }).then((r) => r.data),
  users: () => api.get('/admin/users').then((r) => r.data),
  createUser: (payload) => api.post('/admin/users', payload).then((r) => r.data),
  updateUser: (id, payload) => api.patch(`/admin/users/${id}`, payload).then((r) => r.data),
  resetUserPassword: (id, payload) => api.post(`/auth/users/${id}/password`, payload).then((r) => r.data),
  employees: (params) => api.get('/employees', { params }).then((r) => r.data),
  departments: () => api.get('/departments').then((r) => r.data),
  createDepartment: (payload) => api.post('/departments', payload).then((r) => r.data),
  updateDepartment: (id, payload) => api.patch(`/departments/${id}`, payload).then((r) => r.data),
  positions: () => api.get('/positions').then((r) => r.data),
  createPosition: (payload) => api.post('/positions', payload).then((r) => r.data),
  updatePosition: (id, payload) => api.patch(`/positions/${id}`, payload).then((r) => r.data),
  roles: () => api.get('/admin/roles').then((r) => r.data),
  createRole: (payload) => api.post('/admin/roles', payload).then((r) => r.data),
  updateRole: (id, payload) => api.patch(`/admin/roles/${id}`, payload).then((r) => r.data),
  permissions: () => api.get('/admin/permissions').then((r) => r.data),
  createPermission: (payload) => api.post('/admin/permissions', payload).then((r) => r.data),
}

export const devicesApi = {
  list: () => api.get('/devices').then((r) => r.data),
  get: (id) => api.get(`/devices/${id}`).then((r) => r.data),
  create: (payload) => api.post('/devices', payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/devices/${id}`, payload).then((r) => r.data),
  heartbeats: (id, limit = 100) => api.get(`/devices/${id}/heartbeats`, { params: { limit } }).then((r) => r.data),
}

export const workflowApi = {
  recordConsent: (payload) => api.post('/enrollment/consents', payload).then((r) => r.data),
  enrollmentSessions: (params) => api.get('/enrollment/sessions', { params }).then((r) => r.data),
  startEnrollment: (employeeId) => api.post('/enrollment/sessions', null, { params: { employee_id: employeeId } }).then((r) => r.data),
  uploadEnrollmentPhotos: (id, files) => {
    const form = new FormData()
    files.forEach((file) => form.append('photos', file))
    return api.post(`/enrollment/sessions/${id}/photos`, form).then((r) => r.data)
  },
  submitEnrollment: (id) => api.post(`/enrollment/sessions/${id}/submit`).then((r) => r.data),
  reviewEnrollment: (id, payload) => api.post(`/enrollment/sessions/${id}/review`, payload).then((r) => r.data),
  templates: (params) => api.get('/enrollment/templates', { params }).then((r) => r.data),
}
