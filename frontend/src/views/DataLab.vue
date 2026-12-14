<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { VideoPlay, Upload, Refresh, TrendCharts, Plus, Setting } from '@element-plus/icons-vue'
import { api, allPages, errorText } from '../api'
import { useAuth } from '../store'
import { number } from '../utils'
import Chart from '../components/Chart.vue'
import { replayAlerts, selectCurrentPrediction } from '../forecastView'
const auth = useAuth(), manager = computed(() => auth.profile?.role === 'manager')
const sources = ref<any[]>([]), sourceId = ref<number>(), series = ref<any>({ points: [], predictions: [] }), models = ref<any[]>([])
const busy = ref(false), acting = ref(false), error = ref(''), result = ref<any>(null), seekTime = ref('')
const uploadOpen = ref(false), uploadFile = ref<File | null>(null), preview = ref<any>(null), importing = ref(false)
const ruleOpen = ref(false), threshold = ref(0), ruleNote = ref('')
const sourceOpen = ref(false), availableDevices = ref<any[]>([]), newDevice = ref<number>(), newName = ref(''), newSeries = ref(''), provenance = ref('')
const importErrors = ref<{ line: string; error: string }[]>([])
const replaySummary = ref<any>(null)
const alerts = computed(() => replayAlerts(replaySummary.value?.results || []))
const source = computed(() => sources.value.find(s => s.id === sourceId.value))
const currentModel = computed(() => models.value.find(m => m.id === series.value.model_id))
const lastPoint = computed(() => series.value.points.find((p: any) => p.source_time === series.value.cursor))
const latestPrediction = computed(() => selectCurrentPrediction(series.value.cursor, series.value.predictions))
const chart = computed(() => {
  const points = series.value.points || [], predictions = series.value.predictions || []
  const times = [...new Set<string>([...points.map((p: any) => p.source_time), ...predictions.map((p: any) => p.target_time)])].sort()
  const actual = new Map(points.map((p: any) => [p.source_time, p.OT])), predicted = new Map(predictions.map((p: any) => [p.target_time, p.value]))
  return { color: ['#238874', '#dca54e'], tooltip: { trigger: 'axis' }, legend: { top: 8, right: 20, itemWidth: 18, textStyle: { color: '#6d7d81' } }, grid: { top: 55, left: 50, right: 30, bottom: 70 },
    xAxis: { type: 'category', data: times.map(t => t.slice(5, 16)), axisTick: { show: false }, axisLine: { lineStyle: { color: '#e6edea' } }, axisLabel: { color: '#879696' } },
    yAxis: { type: 'value', scale: true, name: '原始 OT 尺度', nameTextStyle: { color: '#879696' }, splitLine: { lineStyle: { type: 'dashed', color: '#ebefed' } } },
    dataZoom: [{ type: 'inside' }, { type: 'slider', height: 18, bottom: 12, borderColor: '#e3eae6', fillerColor: '#daebe3', handleStyle: { color: '#328e78' } }],
    series: [{ name: '观测油温', type: 'line', symbol: 'none', data: times.map(t => actual.get(t) ?? null), lineStyle: { width: 2 }, markLine: series.value.threshold == null ? undefined : { symbol: 'none', silent: true, lineStyle: { color: '#c48758', type: 'dashed' }, label: { formatter: '演示阈值', position: 'insideEndTop' }, data: [{ yAxis: series.value.threshold }] } },
      { name: '提前1小时预测', type: 'line', symbol: 'none', connectNulls: false, lineStyle: { width: 2, type: 'dashed' }, data: times.map(t => predicted.get(t) ?? null) }],
  }
})
async function load() {
  busy.value = true; error.value = ''
  try {
    const [s, m, d] = await Promise.all([allPages('sources/'), allPages('models/'), manager.value ? allPages('devices/', { available_source: 1 }) : []])
    sources.value = s; models.value = m; availableDevices.value = d
    if (!source.value) sourceId.value = sources.value[0]?.id
    if (sourceId.value) await loadSeries()
  } catch (e) { error.value = errorText(e) } finally { busy.value = false }
}
async function loadSeries() {
  if (!sourceId.value) return
  const selectedId = sourceId.value
  series.value = { points: [], predictions: [] }
  result.value = null
  replaySummary.value = null
  seekTime.value = ''
  try {
    const { data } = await api.get('sources/' + selectedId + '/series/')
    if (sourceId.value !== selectedId) return
    series.value = data
    seekTime.value = data.cursor || ''
  }
  catch (e) { ElMessage.error(errorText(e)) }
}
async function replay(mode: string, steps = 1) {
  acting.value = true
  const selectedId = sourceId.value
  try {
    const { data } = await api.post('sources/' + selectedId + '/replay/', { mode, steps, time: seekTime.value })
    if (sourceId.value !== selectedId) return
    await loadSeries()
    if (sourceId.value !== selectedId || series.value.batch !== data.batch || series.value.cursor !== data.cursor) return
    replaySummary.value = data
    result.value = data.results.at(-1)
    ElMessage.success(mode === 'predict' ? '已检查当前时刻' : '已回放至 ' + data.cursor)
  }
  catch (e) { ElMessage.error(errorText(e)) } finally { acting.value = false }
}
function selectFile(event: Event) { importErrors.value = []; uploadFile.value = (event.target as HTMLInputElement).files?.[0] || null; preview.value = null }
async function importData(check: boolean) {
  if (!uploadFile.value) return ElMessage.warning('请选择CSV文件')
  importing.value = true
  importErrors.value = []
  preview.value = null
  const form = new FormData(); form.append('file', uploadFile.value); if (check) form.append('preview', '1')
  try { const { data } = await api.post(`sources/${sourceId.value}/import/`, form); preview.value = data; if (!check) { ElMessage.success(`导入 ${data.rows_new} 行，跳过 ${data.rows_duplicate} 行重复记录`); uploadOpen.value = false; await load() } }
  catch (e: any) {
    importErrors.value = e.response?.data?.rows || []
    ElMessage.error(errorText(e))
  } finally { importing.value = false }
}
function openRule() { threshold.value = series.value.threshold ?? 0; ruleNote.value = series.value.rule?.description || '自定义演示阈值，不作为设备安全限值'; ruleOpen.value = true }
async function saveRule() {
  if (!ruleNote.value.trim()) return ElMessage.warning('请说明阈值来源与用途')
  try { await api.post('rules/', { source: sourceId.value, threshold: threshold.value, description: ruleNote.value }); ruleOpen.value = false; await loadSeries(); ElMessage.success('规则版本已保存，并开始独立回放批次') }
  catch (e) { ElMessage.error(errorText(e)) }
}
async function createSource() {
  try { const { data } = await api.post('sources/', { device: newDevice.value, name: newName.value, series_key: newSeries.value, provenance: provenance.value }); sourceOpen.value = false; sourceId.value = data.id; await load(); ElMessage.success('数据来源已登记') }
  catch (e) { ElMessage.error(errorText(e)) }
}
async function publish(id: number) { try { await api.post(`models/${id}/publish/`); await load(); ElMessage.success('模型已发布') } catch (e) { ElMessage.error(errorText(e)) } }
onMounted(load)
</script>
<template>
  <div class="page-heading"><div><span class="eyebrow">ANALYTICS / 数据与预测</span><h1>看见变化，提前关注</h1><p>以历史油温与负荷预测下一小时油温，辅助安排检查。</p></div><div class="heading-actions"><el-button v-if="manager" :icon="Plus" @click="sourceOpen = true">登记数据源</el-button><el-button :icon="Refresh" :loading="busy" @click="load">刷新</el-button></div></div>
  <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon />
  <section class="panel source-bar"><div><span class="field-caption">选择设备与序列</span><el-select v-model="sourceId" filterable :disabled="acting || busy" placeholder="请选择数据源" style="width:310px" @change="loadSeries"><el-option v-for="item in sources" :key="item.id" :value="item.id" :label="`${item.device_name} · ${item.series_key}`" /></el-select></div><div class="source-meta"><span class="demo-pill">历史数据回放</span><span v-if="source">{{ number(source.row_count, 0) }} 条记录</span></div><el-button v-if="manager && source" :icon="Upload" @click="uploadOpen = true; preview = null; uploadFile = null; importErrors = []">导入 CSV</el-button></section>
  <el-empty v-if="!source" description="还没有数据源，请由运维负责人登记并导入数据" />
  <template v-else>
    <div class="data-top-stats"><div class="data-stat"><span>当前观测油温</span><strong>{{ number(lastPoint?.OT, 3) }}</strong><small>原始 OT 尺度 · {{ series.cursor || '尚未回放' }}</small></div><div class="data-stat"><span>下一小时预测</span><strong>{{ number(latestPrediction?.value, 3) }}<el-icon><TrendCharts /></el-icon></strong><small>{{ latestPrediction ? latestPrediction.target_time + ' · ' + currentModel?.name : '暂无可用预测' }}</small></div><div class="data-stat"><span>当前演示阈值</span><strong>{{ number(series.threshold, 3) }}</strong><small>当前规则 v{{ series.rule?.version || '—' }} · 需人工确认</small></div></div>
    <section class="panel"><div class="panel-heading"><div><h2>油温趋势与单步预测</h2><p>每个预测点仅使用该目标时刻之前已到达的数据</p></div><el-button v-if="manager" :icon="Setting" @click="openRule">提醒规则</el-button></div><Chart v-if="series.points.length" :option="chart" height="360px" /><el-empty v-else description="暂无数据，请导入CSV" /><div class="chart-foot"><span><i class="legend-dot"></i>{{ source.scale }}</span><span>无时区原始时间 · 模拟设备映射</span></div></section>
    <section v-if="manager" class="panel replay-panel"><div><h3>历史回放控制</h3><p>回放推进时计算预测并生成提醒，重复计算不会重复派单。</p></div><div class="replay-controls"><el-date-picker v-model="seekTime" type="datetime" value-format="YYYY-MM-DD HH:mm:ss" format="YYYY-MM-DD HH:mm" placeholder="选择原始数据时间" /><el-button :disabled="!seekTime" :loading="acting" @click="replay('seek')">从此时刻新建回放</el-button><el-button :loading="acting" :disabled="!lastPoint" @click="replay('predict')">计算当前预测</el-button><el-button type="primary" :disabled="!series.cursor" :icon="VideoPlay" :loading="acting" @click="replay('advance', 6)">推进6小时</el-button></div><el-alert v-if="result?.reason" :title="result.reason" type="warning" :closable="false" show-icon /><p v-if="series.batch" class="replay-reference">回放批次 <code>{{ series.batch }}</code></p>
      <p v-if="replaySummary?.mode === 'advance'">实际推进 {{ replaySummary.hours }} 小时，读取 {{ replaySummary.readings }} 条观测，停在 {{ replaySummary.cursor }}</p>
      <el-alert v-if="replaySummary?.missing.length" :title="'缺少观测时刻 ' + replaySummary.missing.join('、')" type="warning" :closable="false" />
      <div v-if="alerts.length" class="replay-reference">
        <span>本次回放的提醒</span>
        <RouterLink v-for="item in alerts" :key="item.id" :to="'/alerts/' + item.id">{{ item.label }} #{{ item.id }}</RouterLink>
      </div>
      <p class="page-note">数据范围：{{ series.bounds?.first }} 至 {{ series.bounds?.last }}。新回放独立记录；训练截止前的数据不能使用本模型预测。</p></section>
    <div class="data-bottom"><section class="panel"><div class="panel-heading"><div><h2>模型与验证结果</h2><p>{{ currentModel?.name || '暂无已发布模型' }}</p></div><span class="status-tag" :class="currentModel ? 'success' : 'info'"><i></i>{{ currentModel ? '已发布' : '未发布' }}</span></div><template v-if="currentModel?.metrics?.comparison?.random_forest && currentModel.metrics.comparison.persistence"><div class="model-metrics"><div><small>测试 MAE</small><strong>{{ number(currentModel.metrics.comparison.random_forest.mae, 4) }}</strong></div><div><small>持续性基线 MAE</small><strong>{{ number(currentModel.metrics.comparison.persistence.mae, 4) }}</strong></div><div><small>测试样本</small><strong>{{ number(currentModel.metrics.test_rows, 0) }}</strong></div></div><p class="model-note">{{ currentModel.metrics.comparison.random_forest.mae < currentModel.metrics.comparison.persistence.mae ? '在该序列测试区间，随机森林的平均绝对误差低于持续性基线。' : '在该序列测试区间，随机森林的平均绝对误差未低于持续性基线，结果如实保留。' }}</p><p class="page-note">训练截止：{{ currentModel.training_cutoff }}。误差使用原始数值尺度，不代表故障识别准确率。</p></template><el-empty v-else description="需要先登记并发布匹配序列的模型" :image-size="70" /><template v-if="manager"><div v-for="model in models.filter(m => m.station === source.station && m.series_key === source.series_key && !m.is_published)" :key="model.id" class="model-unpublished"><span>{{ model.name }}</span><el-button link type="primary" @click="publish(model.id)">发布此版本</el-button></div></template></section>
      <section class="panel"><div class="panel-heading"><div><h2>近期观测记录</h2><p>来源：{{ source.name }}</p></div></div><el-table :data="[...series.points].reverse().slice(0, 5)" size="small"><el-table-column prop="source_time" label="原始时间" min-width="175" /><el-table-column label="油温 OT" width="105"><template #default="{ row }">{{ number(row.OT, 3) }}</template></el-table-column><el-table-column label="HUFL" width="100"><template #default="{ row }">{{ number(row.HUFL, 3) }}</template></el-table-column></el-table></section></div>
  </template>
  <el-dialog v-model="uploadOpen" title="导入运行数据" width="580px" destroy-on-close :show-close="!importing" :close-on-click-modal="!importing" :close-on-press-escape="!importing"><p>请上传UTF-8编码CSV，最多4MB。字段顺序：</p><code class="field-code">date,HUFL,HULL,MUFL,MULL,LUFL,LULL,OT</code><p class="muted">时间按原始小时记录；重复相同值跳过，冲突值拒绝整批导入。</p><input type="file" accept=".csv" :disabled="importing" @change="selectFile">
    <ul v-if="importErrors.length" role="alert" style="max-height:200px;overflow:auto">
      <li v-for="item in importErrors" :key="item.line">第 {{ item.line }} 行，{{ item.error }}</li>
    </ul>
    <el-alert v-if="preview?.missing_hours" :title="'合并后该时段缺少 ' + preview.missing_hours + ' 小时的观测，连续数据不足时将暂停预测'" type="warning" :closable="false" />
    <el-alert v-if="preview" :title="`预检查：新增 ${preview.rows_new} 行，重复 ${preview.rows_duplicate} 行`" type="success" :closable="false" show-icon /><template #footer><el-button :disabled="importing" @click="uploadOpen = false">取消</el-button><el-button :loading="importing" :disabled="!uploadFile" @click="importData(true)">先预检查</el-button><el-button type="primary" :loading="importing" :disabled="!preview" @click="importData(false)">确认导入</el-button></template></el-dialog>
  <el-dialog v-model="ruleOpen" title="设置演示提醒规则" width="520px"><el-alert title="阈值仅用于历史数据回放，不能作为现场设备的安全限值。" type="warning" :closable="false" /><el-form label-position="top"><el-form-item label="越限阈值（原始OT尺度）"><el-input-number v-model="threshold" :precision="4" /></el-form-item><el-form-item label="来源与用途"><el-input v-model="ruleNote" type="textarea" :rows="3" maxlength="200" /></el-form-item></el-form><template #footer><el-button @click="ruleOpen = false">取消</el-button><el-button type="primary" @click="saveRule">保存新规则版本</el-button></template></el-dialog>
  <el-dialog v-model="sourceOpen" title="登记运行数据来源" width="540px"><el-form label-position="top"><el-form-item label="关联设备"><el-select v-model="newDevice" filterable class="full-width"><el-option v-for="device in availableDevices" :key="device.id" :value="device.id" :label="device.name" /></el-select></el-form-item><el-form-item label="来源名称"><el-input v-model="newName" /></el-form-item><el-form-item label="序列标识"><el-input v-model="newSeries" placeholder="如 ETTh1，需与已登记模型的训练序列一致" /></el-form-item><el-form-item label="数据来源与设备映射说明"><el-input v-model="provenance" type="textarea" :rows="3" /></el-form-item></el-form><template #footer><el-button @click="sourceOpen = false">取消</el-button><el-button type="primary" @click="createSource">登记来源</el-button></template></el-dialog>
</template>
