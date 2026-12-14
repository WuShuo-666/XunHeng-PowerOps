<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Download, Refresh } from '@element-plus/icons-vue'
import { api, allPages, download, errorText } from '../api'
import { businessDate, labels, number } from '../utils'
import Chart from '../components/Chart.vue'
const dueBy = ref(businessDate()), batch = ref('current')
const busy = ref(false), stats = ref<any>({}), models = ref<any[]>([])
const chart = computed(() => ({ tooltip: { trigger: 'item' }, color: ['#2c8c78', '#72aaa0', '#dda953', '#b9cfc4', '#bdc6cc'], legend: { bottom: 8, icon: 'circle' }, series: [{ type: 'pie', radius: ['48%', '72%'], center: ['50%', '44%'], label: { show: false }, data: (stats.value.task_status || []).map((r: any) => ({ name: labels[r.status], value: r.count })) }] }))
const comparison = computed(() => models.value.flatMap(model => Object.entries(model.metrics.comparison || {}).map(([method, result]) => ({ series: model.series_key, method: ({ random_forest: '随机森林回归', persistence: '当前值持续性', previous_day: '前日同小时' } as any)[method], ...(result as any) }))))
async function load() {
  busy.value = true
  try {
    const [s, m] = await Promise.all([
      api.get('dashboard/', { params: { due_by: dueBy.value, batch: batch.value } }),
      allPages('models/'),
    ])
    stats.value = s.data
    models.value = m.filter(row => row.is_published)
  } catch (e) {
    stats.value = {}
    ElMessage.error(errorText(e))
  } finally { busy.value = false }
}
async function exportData(kind: string) {
  try {
    await download('export/', '巡衡-' + kind + '.csv', { kind, date_to: dueBy.value, batch: batch.value, dispatched: 1 })
  } catch (e) { ElMessage.error(errorText(e)) }
}
onMounted(load)
</script>
<template>
  <div class="page-heading"><div><span class="eyebrow">REPORTS / 统计与实验</span><h1>每个结果，都有依据</h1><p>查看运维进展与真实实验结果，分别理解业务完成情况和预测误差。</p></div><el-button :icon="Refresh" :loading="busy" @click="load">刷新统计</el-button></div>
  <section class="panel record-filters">
    <label>截止日期不晚于 <input type="date" aria-label="统计截止日期" v-model="dueBy" :max="businessDate()" :disabled="busy" @change="load"></label>
    <el-select v-model="batch" :disabled="busy" aria-label="关联工单回放范围" style="width:180px" @change="load">
      <el-option label="当前回放批次" value="current" /><el-option label="全部历史批次" value="all" />
    </el-select>
    <span class="muted">按任务和工单的截止日期筛选，显示当前处理状态。巡检来源的工单始终计入。</span>
  </section>
  <div class="report-top"><section class="panel"><div class="panel-heading"><div><h2>巡检状态分布</h2><p>已下发的巡检任务，含已取消任务</p></div></div><Chart :option="chart" height="260px" /></section><section class="panel report-summary"><span class="eyebrow">执行与处置</span><h2>任务进展</h2><div class="focus-row"><span>到期任务完成率</span><strong>{{ stats.task_completion == null ? '—' : number(stats.task_completion, 1) + '%' }}</strong></div><div class="focus-row"><span>当前逾期任务</span><strong>{{ stats.tasks_overdue || 0 }} 项</strong></div><div class="focus-row"><span>未结束工单</span><strong>{{ stats.orders_open || 0 }} 项</strong></div><div class="focus-row"><span>已验收 / 已取消工单</span><strong>{{ stats.orders_closed || 0 }} / {{ stats.orders_cancelled || 0 }} 项</strong></div><div class="focus-row"><span>已验收工单平均用时</span><strong>{{ stats.orders_avg_hours == null ? '—' : number(stats.orders_avg_hours, 2) + ' 小时' }}</strong></div><div class="report-downloads"><el-button :icon="Download" :disabled="busy || !stats.as_of" @click="exportData('tasks')">导出巡检记录</el-button><el-button :icon="Download" :disabled="busy || !stats.as_of" @click="exportData('orders')">导出工单记录</el-button></div><p class="page-note">完成率按筛选范围内截至今日应完成的任务计算，取消任务不计入分母。用时从创建工单算到验收通过。</p></section></div>
  <section class="panel"><div class="panel-heading"><div><h2>油温预测实验对照</h2><p>相同测试时间点 · 真实公开序列 · 原始数值尺度</p></div><span class="demo-pill">测试集未用于参数选择</span></div><el-table :data="comparison" empty-text="暂无可访问的模型实验结果"><el-table-column prop="series" label="序列" width="100" /><el-table-column prop="method" label="方法" min-width="170" /><el-table-column label="MAE" width="115"><template #default="{ row }">{{ number(row.mae, 4) }}</template></el-table-column><el-table-column label="RMSE" width="115"><template #default="{ row }">{{ number(row.rmse, 4) }}</template></el-table-column><el-table-column prop="samples" label="测试样本" width="110" /><el-table-column label="阈值 Precision" min-width="135"><template #default="{ row }">{{ number(row.threshold_precision, 4) }}</template></el-table-column><el-table-column label="阈值 Recall" min-width="130"><template #default="{ row }">{{ number(row.threshold_recall, 4) }}</template></el-table-column></el-table><div class="experiment-notes"><p><strong>评价方式：</strong>按目标时间划分70%训练、15%验证和15%测试，验证集选参后冻结方案；误差越小越好。</p><p><strong>结果边界：</strong>ETTh1 的随机森林 MAE 未超过持续性基线；ETTh2 上误差有所改善。没有越限样本时相关指标显示“—”，不能解释为满分。</p><p><strong>预警含义：</strong>阈值是训练区间油温95%分位数。阈值事件指标不等于真实设备故障识别效果。</p></div></section>
</template>
