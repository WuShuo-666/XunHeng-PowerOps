export const labels: Record<string, string> = { assigned: '待执行', running: '执行中', review: '待复核', completed: '已完成', cancelled: '已取消', closed: '已结束', new: '待确认', confirmed: '已确认', processing: '处理中', draft: '草稿' }
export const tones: Record<string, string> = { assigned: 'info', running: 'primary', review: 'warning', completed: 'success', cancelled: 'info', closed: 'success', new: 'danger', confirmed: 'warning', processing: 'primary' }
export function formatTime(value?: string) { return value ? new Date(value).toLocaleString('zh-CN', { hour12: false, timeZone: 'Asia/Shanghai' }) : '—' }
export function number(value: number | null | undefined, digits = 2) { return value == null ? '—' : Number(value).toLocaleString('zh-CN', { maximumFractionDigits: digits }) }

const statusCodes: Record<string, string[]> = {
  tasks: ['draft', 'assigned', 'running', 'review', 'completed', 'cancelled'],
  alerts: ['new', 'confirmed', 'processing', 'closed'],
  orders: ['assigned', 'running', 'review', 'closed', 'cancelled'],
}
const orderLabels: Record<string, string> = { ...labels, assigned: '待处理', running: '处理中', closed: '已关闭' }

export function recordStatusOptions(kind: string) {
  const captions = kind === 'orders' ? orderLabels : labels
  return (statusCodes[kind] || []).map(value => ({ value, label: captions[value] }))
}


export function businessDate(now = new Date()) {
  return new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit' }).format(now)
}
