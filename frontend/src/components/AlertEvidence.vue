<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { api, errorText } from '../api'
import { ElMessage } from 'element-plus'
import { useAuth } from '../store'
import { formatTime, number } from '../utils'

const auth = useAuth()
const props = defineProps<{ alertId: number; ruleId: number; closed: boolean }>()
const observations = ref<{ id: number; actor_name: string; created_at: string; detail: { note: string } }[]>([])
const note = ref(''), submitting = ref(false)
async function addNote() {
  submitting.value = true
  try {
    await api.post('alerts/' + props.alertId + '/observe/', { note: note.value })
    note.value = ''
    await load()
  } catch (error) { ElMessage.error(errorText(error)) }
  finally { submitting.value = false }
}
type Evidence = { source_time: string; target_time: string; value: number }
type Rule = { version: number; threshold: number; description: string }

const rule = ref<Rule>()
const evidence = ref<Evidence[]>([])
const busy = ref(true)
const failure = ref('')
const controller = new AbortController()

async function load() {
  busy.value = true
  failure.value = ''
  const config = { signal: controller.signal }
  try {
    const [history, appliedRule, notes] = await Promise.all([

      api.get<Evidence[]>(`alerts/${props.alertId}/evidence/`, config),
      api.get<Rule>(`rules/${props.ruleId}/`, config),
      api.get('alerts/' + props.alertId + '/observations/', config),
    ])
    observations.value = notes.data
    evidence.value = history.data
    rule.value = appliedRule.data
  } catch (error) {
    if (!controller.signal.aborted) failure.value = errorText(error)
  } finally {
    busy.value = false
  }
}

onMounted(load)
onBeforeUnmount(() => controller.abort())
</script>

<template>
  <section class="detail-section">
    <h3>触发依据</h3>
    <p v-if="busy" role="status">正在读取触发记录…</p>
    <div v-else-if="failure">
      <el-alert :title="failure" type="error" :closable="false" show-icon />
      <el-button text @click="load">重新读取触发依据</el-button>
    </div>
    <template v-else-if="rule">
      <p>触发时规则 v{{ rule.version }} · 演示阈值 {{ number(rule.threshold, 6) }}</p>
      <p class="muted">{{ rule.description }}</p>
      <el-table :data="evidence" size="small" max-height="280" empty-text="这条提醒还没有触发记录">
        <el-table-column prop="source_time" label="观测时刻" min-width="155" />
        <el-table-column prop="target_time" label="目标时刻" min-width="155" />
        <el-table-column label="触发值" min-width="84">
          <template #default="{ row }">{{ number(row.value, 6) }}</template>
        </el-table-column>
      </el-table>
      <small v-if="evidence.length === 200" class="muted">显示最近 200 条触发记录。</small>
      <h3 v-if="observations.length">补充观察</h3>
      <article class="submission" v-for="entry in observations" :key="entry.id">
        <strong>{{ entry.actor_name }} · {{ formatTime(entry.created_at) }}</strong><p>{{ entry.detail.note }}</p>
      </article>
      <template v-if="auth.profile?.role === 'inspector' && !closed">
        <el-input v-model="note" type="textarea" aria-label="观察结果" maxlength="3000" placeholder="填写现场观察结果" />
        <el-button :loading="submitting" :disabled="!note.trim()" @click="addNote">补充观察</el-button>
      </template>
    </template>
  </section>
</template>
