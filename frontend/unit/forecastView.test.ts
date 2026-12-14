import { describe, expect, it } from 'vitest'
import { selectPublishedModel, selectCurrentPrediction } from '../src/forecastView'

describe('forecast presentation boundaries', () => {
  it('does not label an old prediction as the next hour after a missing forecast', () => {
    const old = { source_time: '2018-04-01 10:00:00', target_time: '2018-04-01 11:00:00', value: 25 }
    expect(selectCurrentPrediction('2018-04-01 11:00:00', [old])).toBeUndefined()
    expect(selectCurrentPrediction('2018-04-01 10:00:00', [old])).toEqual(old)
  })
  it('does not substitute a model from another station even with the same series', () => {
    const models = [{ station: 2, series_key: 'ETTh1', is_published: true }]
    expect(selectPublishedModel({ station: 1, series_key: 'ETTh1' }, models)).toBeUndefined()
  })
  it('requires both matching series and publication in the current station', () => {
    const draft = { station: 1, series_key: 'ETTh1', is_published: false }
    const wrongSeries = { station: 1, series_key: 'ETTh2', is_published: true }
    const active = { station: 1, series_key: 'ETTh1', is_published: true }
    expect(selectPublishedModel({ station: 1, series_key: 'ETTh1' }, [draft, wrongSeries, active])).toBe(active)
  })
})
