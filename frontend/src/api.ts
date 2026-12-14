import axios from 'axios'

export const api = axios.create({ baseURL: '/api/', timeout: 60000 })
let epoch = 0
let refreshing: Promise<string> | null = null

export function setSession(access: string, refresh: string) {
  epoch++
  sessionStorage.setItem('power_access', access)
  sessionStorage.setItem('power_refresh', refresh)
  refreshing = null
}
export function clearSession() {
  epoch++
  sessionStorage.removeItem('power_access')
  sessionStorage.removeItem('power_refresh')
  refreshing = null
}
export function hasSession() { return Boolean(sessionStorage.getItem('power_access')) }
api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('power_access')
  if (token) config.headers.Authorization = `Bearer ${token}`
  ;(config as any)._epoch = epoch
  return config
})
api.interceptors.response.use((response) => {
  if ((response.config as any)._epoch !== epoch) return Promise.reject(new Error('会话已切换，旧请求已丢弃'))
  return response
}, async (error) => {
  const config = error.config
  if (!config || config._epoch !== epoch) throw new Error('会话已切换')
  if (error.response?.status !== 401 || config._retry || config.url.includes('auth/')) throw error
  config._retry = true
  const current = epoch
  const token = sessionStorage.getItem('power_refresh')
  if (!token) { clearSession(); window.dispatchEvent(new Event('power-expired')); throw error }
  if (!refreshing) {
    const pending = axios.post('/api/auth/refresh/', { refresh: token }, { timeout: api.defaults.timeout }).then(({ data }) => {
      if (current !== epoch) throw new Error('会话已切换')
      sessionStorage.setItem('power_access', data.access)
      sessionStorage.setItem('power_refresh', data.refresh || token)
      return data.access as string
    }).finally(() => { if (current === epoch) refreshing = null })
    refreshing = pending
  }
  try {
    const access = await refreshing
    if (current !== epoch) throw new Error('会话已切换')
    config.headers.Authorization = `Bearer ${access}`
    return api(config)
  } catch (failure) {
    if (current === epoch) { clearSession(); window.dispatchEvent(new Event('power-expired')) }
    throw failure
  }
})

export function errorText(error: any): string {
  const data = error.response?.data
  if (typeof data?.detail === 'string') return data.detail
  if (data) return Object.entries(data).map(([key, val]) => `${key}: ${typeof val === 'object' ? JSON.stringify(val) : val}`).join('；').slice(0, 400)
  return error.message || '请求失败，请稍后重试'
}
export async function download(url: string, name: string, params?: Record<string, string | number | undefined>) {
  const { data } = await api.get(url, { params, responseType: 'blob' })
  const href = URL.createObjectURL(data)
  const anchor = document.createElement('a')
  anchor.href = href; anchor.download = name; anchor.click()
  setTimeout(() => URL.revokeObjectURL(href), 1000)
}


export async function allPages(url: string, filters: Record<string, string | number> = {}) {
  const rows: Record<string, any>[] = []
  for (let page = 1; ; page++) {
    const { data } = await api.get(url, { params: { ...filters, page_size: 100, page } })
    rows.push(...data.results)
    if (!data.next) return rows
  }
}
