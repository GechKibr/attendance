import { create } from 'zustand'
import { authApi } from '../api/client'

export const useAuthStore = create((set) => ({
  user: null,
  loading: true,
  initialized: false,
  async initialize() {
    const token = localStorage.getItem('attendance_token')
    if (!token) return set({ loading: false, initialized: true })
    try {
      const user = await authApi.me()
      set({ user, loading: false, initialized: true })
    } catch {
      localStorage.removeItem('attendance_token')
      set({ user: null, loading: false, initialized: true })
    }
  },
  async login(payload) {
    const result = await authApi.login(payload)
    localStorage.setItem('attendance_token', result.access_token)
    set({ user: result.user, loading: false, initialized: true })
    return result
  },
  async logout() {
    const token = localStorage.getItem('attendance_token')
    try {
      if (token) await authApi.logout()
    } finally {
      localStorage.removeItem('attendance_token')
      set({ user: null })
    }
  },
}))

window.addEventListener('attendance:logout', () => useAuthStore.getState().logout())
