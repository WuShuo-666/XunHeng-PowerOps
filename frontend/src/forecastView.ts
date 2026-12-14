type Source = { station: number; series_key: string }
type Model = { station: number; series_key: string; is_published: boolean }
type Prediction = { source_time: string; target_time: string; value: number }

export function selectPublishedModel<T extends Model>(source: Source | undefined, models: T[]): T | undefined {
  return source && models.find(model => model.station === source.station &&
    model.series_key === source.series_key && model.is_published)
}

export function selectCurrentPrediction<T extends Prediction>(cursor: string | undefined, predictions: T[]): T | undefined {
  return cursor ? [...predictions].reverse().find(prediction => prediction.source_time === cursor) : undefined
}


type ReplayPoint = { observed_alert?: number | null; forecast_alert?: number | null }
export function replayAlerts(results: ReplayPoint[]) {
  const alerts = new Map<number, string>()
  for (const row of results) {
    if (row.observed_alert) alerts.set(row.observed_alert, '当前油温越限')
    if (row.forecast_alert) alerts.set(row.forecast_alert, '下一小时风险')
  }
  return Array.from(alerts, ([id, label]) => ({ id, label }))
}
