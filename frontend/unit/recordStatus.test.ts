import { expect, it } from 'vitest'
import { recordStatusOptions } from '../src/utils'

it('uses the work order captions displayed in its rows without changing the API codes', () => {
  expect(recordStatusOptions('orders')).toEqual([
    { value: 'assigned', label: '待处理' },
    { value: 'running', label: '处理中' },
    { value: 'review', label: '待复核' },
    { value: 'closed', label: '已关闭' },
    { value: 'cancelled', label: '已取消' },
  ])
  expect(recordStatusOptions('tasks')).toContainEqual({ value: 'running', label: '执行中' })
  expect(recordStatusOptions('alerts')).toContainEqual({ value: 'closed', label: '已结束' })
})
