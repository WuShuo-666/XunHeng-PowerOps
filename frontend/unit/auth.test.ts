import { beforeEach, describe, expect, it, vi } from 'vitest'
import axios from 'axios'
import MockAdapter from 'axios-mock-adapter'

const values = new Map<string, string>()
vi.stubGlobal('sessionStorage', { getItem: (key: string) => values.get(key) ?? null, setItem: (key: string, value: string) => values.set(key, value), removeItem: (key: string) => values.delete(key) })
vi.stubGlobal('window', new EventTarget())
const { api, clearSession, setSession } = await import('../src/api')
const mock = new MockAdapter(api), authMock = new MockAdapter(axios)
beforeEach(() => { mock.reset(); authMock.reset(); values.clear(); clearSession() })

describe('session boundaries', () => {
  it('attaches only the current token', async () => {
    setSession('current-user', 'refresh')
    mock.onGet('me/').reply(config => [200, { header: config.headers?.Authorization }])
    expect((await api.get('me/')).data.header).toBe('Bearer current-user')
  })
  it('discards responses from a previous identity', async () => {
    let finish!: (value: [number, object]) => void
    mock.onGet('devices/').reply(() => new Promise(resolve => { finish = resolve }))
    setSession('first', 'refresh-first')
    const request = api.get('devices/')
    await vi.waitFor(() => expect(finish).toBeTypeOf('function'))
    setSession('second', 'refresh-second')
    finish([200, { privateData: 'first-user' }])
    await expect(request).rejects.toThrow('会话已切换')
  })
  it('does not restore a session when refresh finishes after logout', async () => {
    let finish!: (value: [number, object]) => void
    mock.onGet('devices/').reply(401)
    authMock.onPost('/api/auth/refresh/').reply(() => new Promise(resolve => { finish = resolve }))
    setSession('expired', 'valid-refresh')
    const request = api.get('devices/')
    await vi.waitFor(() => expect(finish).toBeTypeOf('function'))
    clearSession()
    finish([200, { access: 'must-not-return', refresh: 'rotated' }])
    await expect(request).rejects.toThrow('会话已切换')
    expect(values.has('power_access')).toBe(false)
  })
  it('refreshes once for concurrent expired requests', async () => {
    setSession('expired', 'valid-refresh')
    mock.onGet('devices/').reply(config => config.headers?.Authorization === 'Bearer renewed' ? [200, {}] : [401])
    authMock.onPost('/api/auth/refresh/').reply(async () => { await new Promise(resolve => setTimeout(resolve, 20)); return [200, { access: 'renewed', refresh: 'rotated' }] })
    await Promise.all([api.get('devices/'), api.get('devices/')])
    expect(authMock.history.post).toHaveLength(1)
    expect(values.get('power_refresh')).toBe('rotated')
  })
})
