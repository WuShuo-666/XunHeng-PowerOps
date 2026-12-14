import { describe, expect, it, vi } from 'vitest'
import MockAdapter from 'axios-mock-adapter'
import { api, allPages } from '../src/api'
import { businessDate } from '../src/utils'
import { replayAlerts } from '../src/forecastView'

describe('业务日期和筛选范围', () => {
  it('uses the Shanghai calendar across midnight', () => {
    expect(businessDate(new Date('2026-12-11T15:59:59Z'))).toBe('2026-12-11')
    expect(businessDate(new Date('2026-12-11T16:00:00Z'))).toBe('2026-12-12')
  })
  it.each([99, 100, 101])('loads %i records with the same device filter on each page', async count => {
    vi.stubGlobal('sessionStorage', { getItem: () => null })
    const mock = new MockAdapter(api)
    try {
      const rows = Array.from({ length: count }, (_, index) => ({ id: index + 1 }))
      mock.onGet('tasks/').reply(({ params }) => {
        expect(params.device).toBe(12)
        expect(params.dispatchable).toBe(1)
        const end = params.page * params.page_size
        return [200, { results: rows.slice(end - 100, end), next: end < count ? 'next' : null }]
      })
      expect(await allPages('tasks/', { device: 12, dispatchable: 1 })).toEqual(rows)
      expect(mock.history.get).toHaveLength(count > 100 ? 2 : 1)
    } finally {
      mock.restore()
      vi.unstubAllGlobals()
    }
  })
  it('keeps distinct alerts before a quiet final hour', () => {
    expect(replayAlerts([{ observed_alert: 7 }, { observed_alert: 7, forecast_alert: 9 }, {}]))
      .toEqual([{ id: 7, label: '当前油温越限' }, { id: 9, label: '下一小时风险' }])
  })
})
