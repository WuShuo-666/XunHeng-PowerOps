import { defineStore } from 'pinia'
import { api, clearSession, setSession } from './api'
export interface Profile { id: number; name: string; username: string; role: string; role_label: string; demo: boolean; stations: { id: number; name: string }[] }
export const useAuth = defineStore('auth', {
  state: () => ({ profile: null as Profile | null, generation: 0 }),
  actions: {
    async load() { this.profile = (await api.get('me/')).data },
    async login(username: string, password: string) {
      clearSession(); this.profile = null; this.generation++
      const { data } = await api.post('auth/login/', { username, password })
      setSession(data.access, data.refresh)
      await this.load()
    },
    async logout() {
      const token = sessionStorage.getItem('power_refresh')
      try { if (token) await api.post('auth/logout/', { refresh: token }) } catch { /* local logout always succeeds */ }
      this.expire()
    },
    expire() { clearSession(); this.profile = null; this.generation++ },
  },
})
