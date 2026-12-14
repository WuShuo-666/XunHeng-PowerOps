import { createServer } from 'node:http'
import type { AddressInfo } from 'node:net'
import axios from 'axios'
import MockAdapter from 'axios-mock-adapter'
import { expect, it, vi } from 'vitest'

it('ends a stalled refresh, expires concurrent requests once and permits a new login', async () => {
  const values = new Map<string, string>()
  vi.stubGlobal('sessionStorage', {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
    removeItem: (key: string) => values.delete(key),
  })
  const events = new EventTarget(), expired = vi.fn()
  events.addEventListener('power-expired', expired)
  vi.stubGlobal('window', events)
  const { api, clearSession, setSession } = await import('../src/api')
  const mock = new MockAdapter(api)
  let refreshRequests = 0
  // Use an actual HTTP connection which accepts the refresh but never responds.
  const server = createServer((_request, _response) => { refreshRequests++ })
  await new Promise<void>(resolve => server.listen(0, '127.0.0.1', resolve))
  const previousBase = axios.defaults.baseURL, previousTimeout = api.defaults.timeout
  axios.defaults.baseURL = `http://127.0.0.1:${(server.address() as AddressInfo).port}`
  api.defaults.timeout = 100
  let deadline: ReturnType<typeof setTimeout> | undefined
  try {
    setSession('expired', 'refresh')
    mock.onGet('devices/').reply(config => config.headers?.Authorization === 'Bearer new-login' ? [200, []] : [401])
    const requests = Promise.all([api.get('devices/'), api.get('devices/')].map(request =>
      request.then(() => 'unexpected-success', error => error.code)))
    const outcome = await Promise.race([
      requests,
      new Promise(resolve => { deadline = setTimeout(() => resolve('refresh-still-pending'), 2000) }),
    ])
    expect(outcome).toEqual(['ECONNABORTED', 'ECONNABORTED'])
    expect(refreshRequests).toBe(1)
    expect(expired).toHaveBeenCalledTimes(1)
    expect(values.size).toBe(0)
    setSession('new-login', 'new-refresh')
    expect((await api.get('devices/')).status).toBe(200)
    expect(values.get('power_access')).toBe('new-login')
  } finally {
    clearTimeout(deadline)
    clearSession()
    server.closeAllConnections()
    await new Promise<void>(resolve => server.close(() => resolve()))
    mock.restore()
    api.defaults.timeout = previousTimeout
    axios.defaults.baseURL = previousBase
    vi.unstubAllGlobals()
  }
})
