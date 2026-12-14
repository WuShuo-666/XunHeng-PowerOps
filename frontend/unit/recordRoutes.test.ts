import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { router } from '../src/router'
import { useAuth } from '../src/store'

vi.mock('vue-router', async importOriginal => {
  const actual = await importOriginal<typeof import('vue-router')>()
  return { ...actual, createWebHistory: actual.createMemoryHistory }
})

beforeEach(() => {
  setActivePinia(createPinia())
  vi.stubGlobal('sessionStorage', { getItem: () => 'test-session' })
})
afterEach(() => vi.unstubAllGlobals())

function signInAs(role: string) {
  useAuth().profile = { id: 1, username: role, name: role, role, role_label: role, stations: [], demo: true }
}

it('opens each record by its own ID and keeps its list available', async () => {
  signInAs('manager')
  for (const section of ['alerts', 'orders', 'tasks']) {
    await router.push('/' + section + '/42')
    expect(router.currentRoute.value.meta.kind).toBe(section)
    expect(router.currentRoute.value.params.recordId).toBe('42')
    await router.push('/' + section)
    expect(router.currentRoute.value.meta.kind).toBe(section)
    expect(router.currentRoute.value.params.recordId).toBeFalsy()
  }
})

it('applies the existing role guard on a direct record link', async () => {
  signInAs('admin')
  await router.push('/orders/32')
  expect(router.currentRoute.value.path).toBe('/')
  signInAs('inspector')
  await router.push('/orders/32')
  expect(router.currentRoute.value.path).toBe('/orders/32')
})

it('requires login when opening a saved record address without a session', async () => {
  vi.stubGlobal('sessionStorage', { getItem: () => null })
  await router.push('/alerts/71')
  expect(router.currentRoute.value.path).toBe('/login')
})
