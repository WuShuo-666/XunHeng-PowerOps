<script setup lang="ts">
import { ref, watch } from 'vue'
import { api, errorText } from '../api'
import StatusTag from './StatusTag.vue'

const props = defineProps<{ deviceId: number }>()
const sections = { tasks: '巡检任务', alerts: '异常提醒', orders: '处理工单' }
const selected = ref<keyof typeof sections>('tasks')
interface RecordSummary {
  id: number
  title?: string
  kind_label?: string
  due_date?: string
  last_time?: string
  assignee_name?: string
  status: string
  status_label: string
}
const rows = ref<RecordSummary[]>([])
const count = ref(0)
const busy = ref(false)
const failure = ref('')
const retry = ref(0)

watch([selected, () => props.deviceId, retry], async ([kind, device], _, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  busy.value = true
  failure.value = ''
  rows.value = []
  count.value = 0
  try {
    const { data } = await api.get(`${kind}/`, {
      params: { device, page_size: 5 }, signal: controller.signal,
    })
    if (!controller.signal.aborted) {
      rows.value = data.results
      count.value = data.count
    }
  } catch (error) {
    if (!controller.signal.aborted) failure.value = errorText(error)
  } finally {
    if (!controller.signal.aborted) busy.value = false
  }
}, { immediate: true })
</script>

<template>
  <section class="detail-section device-history" aria-label="设备历史">
    <h3>设备历史</h3>
    <el-tabs v-model="selected">
      <el-tab-pane v-for="(label, key) in sections" :key="key" :name="key" :label="label" />
    </el-tabs>
    <p v-if="busy" role="status" class="muted">正在读取记录…</p>
    <div v-else-if="failure">
      <el-alert :title="failure" type="error" :closable="false" />
      <el-button text @click="retry++">重新读取</el-button>
    </div>
    <p v-else-if="!count" class="muted">暂无可查看的{{ sections[selected] }}</p>
    <template v-else>
      <RouterLink v-for="row in rows" :key="row.id" class="history-row"
        :to="{ path: '/' + selected + '/' + row.id, query: { device: deviceId } }">
        <span>{{ row.title || row.kind_label }} #{{ row.id }}
          <small>{{ row.last_time || (row.assignee_name + ' · 截止 ' + row.due_date) }}</small>
        </span>
        <StatusTag :status="row.status" :label="row.status_label" />
      </RouterLink>
      <RouterLink class="history-all" :to="{ path: '/' + selected, query: { device: deviceId } }">
        查看全部 {{ count }} 条{{ sections[selected] }} →
      </RouterLink>
    </template>
  </section>
</template>

<style scoped>
.device-history { font-size: 13px; }
.history-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
  overflow-wrap: anywhere;
}
.history-row small { display: block; color: #657976; margin-top: 5px; }
.history-row:hover, .history-all { color: var(--el-color-primary); }
.history-all { display: inline-block; margin-top: 16px; }
</style>
