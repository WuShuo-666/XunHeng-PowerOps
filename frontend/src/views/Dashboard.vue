<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, Box, CircleCheck, Bell, List, Plus, Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { api, errorText } from '../api'
import { useAuth } from '../store'
import { number } from '../utils'
import Chart from '../components/Chart.vue'
import StatusTag from '../components/StatusTag.vue'
const auth = useAuth(), router = useRouter()
const batch = ref('current')
const busy = ref(false), stats = ref<any>({}), trend = ref<any>(null), sourceName = ref('')
const admin = computed(() => auth.profile?.role === 'admin')
const cards = computed(() => admin.value ? [
  { label: '设备档案', value: stats.value.devices, note: '已登记的模拟设备', icon: Box, route: '/devices', accent: 'green' },
  { label: '启用设备', value: stats.value.active_devices, note: '允许分派新任务', icon: CircleCheck, route: '/devices', accent: 'blue' },
  { label: '管理站房', value: stats.value.stations, note: '站房与设备归属', icon: List, route: '/stations', accent: 'amber' },
  { label: '业务账号', value: stats.value.users, note: '按角色与站房授权', icon: Bell, route: '/users', accent: 'purple' },
] : [
  { label: '纳管设备', value: stats.value.devices, note: `${stats.value.active_devices || 0} 台启用中`, icon: Box, route: '/devices', accent: 'green' },
  { label: '待执行巡检', value: stats.value.tasks_pending, note: '执行中 ' + (stats.value.tasks_running || 0) + ' 项 · 待复核 ' + (stats.value.tasks_review || 0) + ' 项', icon: List, route: '/tasks', accent: 'blue' },
  { label: '未结束提醒', value: stats.value.alerts_open, note: batch.value === 'current' ? '各设备当前回放批次' : '全部历史回放批次', icon: Bell, route: '/alerts', accent: 'amber' },
  { label: '处理中工单', value: stats.value.orders_open, note: `${stats.value.orders_review || 0} 项等待复核`, icon: CircleCheck, route: '/orders', accent: 'purple' },
])
const chartOption = computed(() => ({ color: ['#218974', '#d99d3c'], tooltip: { trigger: 'axis' }, grid: { left: 46, right: 26, top: 22, bottom: 45 },
  xAxis: { type: 'category', data: trend.value?.points?.map((p: any) => p.source_time.slice(5, 16)) || [], axisLabel: { color: '#869397', interval: 31 }, axisLine: { lineStyle: { color: '#e9eeee' } }, axisTick: { show: false } },
  yAxis: { type: 'value', scale: true, axisLabel: { color: '#869397' }, splitLine: { lineStyle: { color: '#edf1ef', type: 'dashed' } } },
  series: [{ name: '历史油温（原始尺度）', type: 'line', symbol: 'none', smooth: false, lineStyle: { width: 2.5 }, areaStyle: { color: '#e8f3ef', opacity: .8 }, data: trend.value?.points?.map((p: any) => p.OT) || [] }] }))
async function load() {
  busy.value = true
  try {
    stats.value = (await api.get('dashboard/', { params: { batch: batch.value } })).data
    if (!admin.value) {
      const sources = (await api.get('sources/')).data.results
      if (sources.length) { sourceName.value = sources[0].device_name; trend.value = (await api.get(`sources/${sources[0].id}/series/`)).data }
    }
  } catch (e) { ElMessage.error(errorText(e)) } finally { busy.value = false }
}
onMounted(load)
</script>
<template>
  <div class="page-heading"><div><span class="eyebrow">OVERVIEW / 运行概览</span><h1>{{ auth.profile?.name }}，工作顺利</h1><p>关注设备变化，跟进每一项巡检与处置。</p></div><div class="heading-actions"><el-select v-if="!admin" v-model="batch" :disabled="busy" aria-label="提醒及关联工单统计范围" style="width:165px" @change="load"><el-option label="当前回放批次" value="current" /><el-option label="全部历史批次" value="all" /></el-select><el-button :icon="Refresh" :loading="busy" @click="load">刷新概览</el-button><el-button type="primary" :icon="Plus" @click="router.push(admin ? '/devices' : '/tasks')">{{ admin ? '管理设备' : '查看巡检任务' }}</el-button></div></div>
  <div v-loading="busy" class="stats-grid"><button v-for="card in cards" :key="card.label" class="stat-card" @click="router.push(card.route)"><div class="stat-top"><span>{{ card.label }}</span><el-icon class="stat-icon" :class="card.accent"><component :is="card.icon" /></el-icon></div><div class="stat-value">{{ number(card.value, 0) }}<small>{{ card.route === '/devices' ? '台' : '项' }}</small></div><div class="stat-note">{{ card.note }}<el-icon><ArrowRight /></el-icon></div></button></div>
  <template v-if="!admin">
    <div class="dashboard-middle"><section class="panel"><div class="panel-heading"><div><h2>设备油温趋势</h2><p>{{ sourceName }} · 最近168小时历史记录</p></div><el-button link type="primary" @click="router.push('/data')">查看数据 <el-icon><ArrowRight /></el-icon></el-button></div><Chart v-if="trend?.points?.length" :option="chartOption" height="275px" /><el-empty v-else description="暂无可用运行数据" /><div class="chart-foot"><span><i class="legend-dot"></i>公开 ETT 数据 · 原始 OT 尺度</span><span>回放至 {{ trend?.cursor || '—' }}</span></div></section>
      <section class="panel focus-panel"><span class="eyebrow">本日工作关注</span><h2>让待办逐项完成</h2><div class="completion-value">{{ number(stats.task_completion, 1) }}<span v-if="stats.task_completion != null">%</span></div><p>截至今日应完成巡检的完成率</p><el-progress :percentage="stats.task_completion || 0" :show-text="false" :stroke-width="6" color="#308b78" /><div class="focus-row"><span>逾期巡检</span><strong>{{ stats.tasks_overdue || 0 }} 项</strong></div><div class="focus-row"><span>等待工单复核</span><strong>{{ stats.orders_review || 0 }} 项</strong></div><el-button @click="router.push('/tasks')" class="full-width">进入任务列表 <el-icon><ArrowRight /></el-icon></el-button><small>仅统计已下发且未取消的任务，截止日次日才计逾期。</small></section></div>
    <div class="dashboard-bottom"><section class="panel"><div class="panel-heading"><div><h2>近期巡检任务</h2><p>有责任人、有期限、有执行记录</p></div><el-button link @click="router.push('/tasks')">全部任务 <el-icon><ArrowRight /></el-icon></el-button></div><el-table :data="stats.recent_tasks || []" empty-text="暂无巡检任务"><el-table-column label="任务" min-width="180"><template #default="{ row }"><strong class="table-primary">{{ row.title }}</strong><small class="table-secondary">{{ row.device_name }}</small></template></el-table-column><el-table-column prop="assignee_name" label="执行人" width="85" /><el-table-column prop="due_date" label="截止日期" width="110" /><el-table-column label="状态" width="100"><template #default="{ row }"><StatusTag :status="row.status" /></template></el-table-column></el-table></section>
      <section class="panel"><div class="panel-heading"><div><h2>异常提醒</h2><p>{{ batch === 'current' ? '各设备当前回放批次' : '全部历史批次' }} · 含关联工单统计</p></div><el-button link @click="router.push('/alerts')">全部提醒 <el-icon><ArrowRight /></el-icon></el-button></div><el-empty v-if="!stats.recent_alerts?.length" description="暂无异常提醒" :image-size="70" /><button v-for="alert in stats.recent_alerts" :key="alert.id" class="alert-preview" @click="router.push('/alerts')"><span class="alert-symbol"><el-icon><Bell /></el-icon></span><span><strong>{{ alert.device_name }}</strong><small>{{ alert.kind_label }} · {{ alert.last_time.slice(0, 16) }}</small></span><StatusTag :status="alert.status" /></button><div class="inline-note">提醒依据为演示规则，需由负责人结合记录判断。</div></section></div>
  </template>
  <section v-else class="panel admin-welcome"><div><span class="eyebrow">管理基础信息</span><h2>清楚的设备归属，是协作的起点。</h2><p>为站房建立设备档案，并为运维负责人、巡检人员配置对应访问范围。</p></div><div class="admin-actions"><el-button @click="router.push('/stations')">管理站房</el-button><el-button type="primary" @click="router.push('/users')">配置账号与授权</el-button></div></section>
</template>
