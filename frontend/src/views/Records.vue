<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Plus, Search, Refresh, Download, Upload, ArrowRight } from '@element-plus/icons-vue'
import { api, allPages, download, errorText } from '../api'
import { useAuth } from '../store'
import { businessDate, formatTime, number, recordStatusOptions } from '../utils'
import StatusTag from '../components/StatusTag.vue'
import AlertEvidence from '../components/AlertEvidence.vue'
import DeviceHistory from '../components/DeviceHistory.vue'

type Row = Record<string, any>
interface Field { key: string; label: string; type?: string; required?: boolean; options?: { label: string; value: any }[] }
const route = useRoute(), router = useRouter(), auth = useAuth()
const kind = computed(() => String(route.meta.kind))
const entryPath = route.path
let detailRequest = 0
const resolutionLabels: Record<string, string> = {
  false_positive: '误报', no_action: '无需处理', processed: '已处理', cancelled: '取消处置',
}
const manager = computed(() => auth.profile?.role === 'manager'), admin = computed(() => auth.profile?.role === 'admin')
const rows = ref<Row[]>([]), total = ref(0), page = ref(1), busy = ref(false), query = ref(''), failure = ref('')
const filterable = computed(() => ['tasks', 'orders', 'alerts'].includes(kind.value))
const filter = reactive({ device: '', status: '', date_from: '', date_to: '' })
const dateLabel = computed(() => kind.value === 'alerts' ? '原始数据日期' : '截止日期')
const exporting = ref(false)
let listRequest = 0
const devices = ref<Row[]>([]), people = ref<Row[]>([]), stations = ref<Row[]>([]), eligibleAlerts = ref<Row[]>([]), eligibleTasks = ref<Row[]>([])
const selected = ref<Row | null>(null), detailOpen = ref(false), attached = ref<Row[]>([]), photoUrl = ref(''), fileInput = ref<HTMLInputElement>()
const editing = ref(false), formKind = ref(''), editId = ref<number | null>(null), saving = ref(false), form = reactive<Row>({}), preset = reactive<Row>({})
const operation = ref(''), actionOpen = ref(false), actionNote = ref(''), checks = reactive<Record<string, string>>({})
const subtitles: Row = { devices: '统一设备档案，追溯巡检、运行数据与处理历史。', tasks: '把每一次检查落实到人，记录过程与复核结果。', plans: '配置巡检周期，按计划生成到期任务。', alerts: '区分当前越限与未来风险，确认依据后安排处置。', orders: '跟进派工、处理与复核，保留完整的处置记录。', users: '按职责配置角色，按站房划定数据访问范围。', stations: '维护站房信息，明确设备与人员的管理范围。', audits: '追溯关键操作、权限变更与业务状态变化。' }
const canCreate = computed(() => (admin.value && ['devices', 'users', 'stations'].includes(kind.value)) || (manager.value && ['tasks', 'plans', 'orders'].includes(kind.value)))
const statusOptions = computed(() => recordStatusOptions(kind.value))
const columns = computed(() => ({
  devices: [{ prop: 'code', label: '设备编号', width: 110 }, { prop: 'name', label: '设备名称', min: 190 }, { prop: 'station_name', label: '所属站房', min: 140 }, { prop: 'responsible', label: '责任人', width: 100 }, { prop: 'is_active', label: '设备状态', width: 100 }],
  tasks: [{ prop: 'title', label: '任务名称', min: 180 }, { prop: 'device_name', label: '关联设备', min: 170 }, { prop: 'assignee_name', label: '执行人', width: 95 }, { prop: 'due_date', label: '截止日期', width: 115 }, { prop: 'status', label: '状态', width: 105 }],
  plans: [{ prop: 'title', label: '计划名称', min: 170 }, { prop: 'device_name', label: '关联设备', min: 170 }, { prop: 'assignee_name', label: '执行人', width: 95 }, { prop: 'period_days', label: '周期 / 天', width: 100 }, { prop: 'next_due', label: '下次到期', width: 115 }, { prop: 'is_active', label: '状态', width: 90 }],
  alerts: [{ prop: 'device_name', label: '设备', min: 180 }, { prop: 'kind_label', label: '提醒类型', min: 155 }, { prop: 'value', label: '触发值', width: 100 }, { prop: 'threshold', label: '演示阈值', width: 100 }, { prop: 'last_time', label: '原始数据时间', min: 175 }, { prop: 'status', label: '状态', width: 105 }],
  orders: [{ prop: 'title', label: '工单名称', min: 180 }, { prop: 'device_name', label: '关联设备', min: 165 }, { prop: 'assignee_name', label: '执行人', width: 95 }, { prop: 'due_date', label: '截止日期', width: 115 }, { prop: 'status', label: '状态', width: 105 }],
  users: [{ prop: 'username', label: '登录账号', min: 130 }, { prop: 'display_name', label: '姓名', min: 130 }, { prop: 'role_label', label: '业务角色', min: 160 }, { prop: 'stations', label: '授权站房', min: 170 }, { prop: 'is_active', label: '账号状态', width: 100 }],
  stations: [{ prop: 'code', label: '站房编号', width: 140 }, { prop: 'name', label: '站房名称', min: 170 }, { prop: 'location', label: '位置', min: 220 }],
  audits: [{ prop: 'actor_name', label: '操作人', width: 120 }, { prop: 'action', label: '操作', min: 180 }, { prop: 'object_type', label: '对象类型', min: 130 }, { prop: 'object_id', label: '对象编号', width: 110 }, { prop: 'created_at', label: '操作时间', min: 190 }],
} as Record<string, { prop: string; label: string; width?: number; min?: number }[]>)[kind.value] || [])
function options(values: Row[], label: string) { return values.map(v => ({ label: String(v[label]), value: v.id })) }
const fields = computed<Field[]>(() => {
  const deviceField: Field = { key: 'device', label: '关联设备', type: 'select', required: true, options: options(devices.value.filter(d => d.is_active), 'name') }
  const personField: Field = { key: 'assignee', label: '执行人员', type: 'select', required: true, options: options(people.value, 'display_name') }
  const taskFields: Field[] = [{ key: 'title', label: formKind.value === 'plans' ? '计划名称' : '任务名称', required: true }, deviceField, personField,
    { key: formKind.value === 'plans' ? 'next_due' : 'due_date', label: formKind.value === 'plans' ? '首次到期日' : '截止日期', type: 'date', required: true },
    { key: 'checklist_text', label: '检查项目（每行一项）', type: 'textarea', required: true }]
  if (formKind.value === 'devices') return [
    { key: 'code', label: '设备编号', required: true },
    { key: 'name', label: '设备名称', required: true },
    { key: 'station', label: '所属站房', type: 'select', required: true, options: options(stations.value, 'name') },
    { key: 'installation_location', label: '安装位置' },
    { key: 'model_name', label: '设备型号' },
    { key: 'responsible', label: '责任人' },
    { key: 'commissioned_on', label: '投运日期', type: 'date' },
    { key: 'is_active', label: '启用设备', type: 'switch' },
    { key: 'description', label: '档案说明', type: 'textarea' },
  ]
  if (formKind.value === 'stations') return [{ key: 'code', label: '站房编号', required: true }, { key: 'name', label: '站房名称', required: true }, { key: 'location', label: '位置' }, { key: 'description', label: '说明', type: 'textarea' }]
  if (formKind.value === 'users') return [{ key: 'username', label: '登录账号', required: true }, { key: 'display_name', label: '姓名', required: true }, { key: 'role', label: '业务角色', required: true, type: 'select', options: [{ label: '系统管理员', value: 'admin' }, { label: '运维负责人', value: 'manager' }, { label: '巡检人员', value: 'inspector' }] }, { key: 'stations', label: '授权站房', type: 'multiselect', options: options(stations.value, 'name') }, { key: 'password', label: editId.value ? '重设密码（留空保持）' : '登录密码（至少10位）', type: 'password', required: !editId.value }, { key: 'is_active', label: '启用账号', type: 'switch' }]
  if (formKind.value === 'tasks') return [...taskFields, { key: 'status', label: '保存方式', type: 'select', options: [{ label: '立即分派', value: 'assigned' }, { label: '保存草稿', value: 'draft' }] }]
  if (formKind.value === 'plans') return [...taskFields, { key: 'period_days', label: '巡检间隔（天）', type: 'number', required: true }, { key: 'is_active', label: '启用计划', type: 'switch' }]
  if (formKind.value === 'orders') {
    const sourceFields: Field[] = preset.alert || preset.task ? [] : [{ key: 'source_type', label: '问题来源', type: 'select', options: [{ label: '已确认提醒', value: 'alert' }, { label: '已提交巡检', value: 'task' }] },
      { key: form.source_type || 'alert', label: '来源记录', required: true, type: 'select', options: form.source_type === 'task' ? eligibleTasks.value.map(t => ({ value: t.id, label: t.device_name + ' · ' + t.title + ' #' + t.id })) : eligibleAlerts.value.map(a => ({ label: `${a.device_name} · ${a.kind_label} #${a.id}`, value: a.id })) }]
    return [{ key: 'title', label: '工单名称', required: true }, deviceField, ...sourceFields, personField, { key: 'due_date', label: '截止日期', type: 'date', required: true }, { key: 'description', label: '处理要求', type: 'textarea', required: true }]
  }
  return []
})
function recordParams() {
  return Object.fromEntries(Object.entries(filter).filter(([, value]) => value))
}
function applyFilters() {
  page.value = 1
  void router.replace({ path: route.path, query: recordParams() })
}
function clearFilters() {
  Object.assign(filter, { device: '', status: '', date_from: '', date_to: '' })
  applyFilters()
}
async function load() {
  const request = ++listRequest
  busy.value = true
  failure.value = ''
  try {
    const params = { ...recordParams(), page: page.value, q: query.value || undefined }
    const { data } = await api.get(`${kind.value}/`, { params })
    if (request !== listRequest) return
    rows.value = data.results
    total.value = data.count
  } catch (error) {
    if (request !== listRequest) return
    rows.value = []
    total.value = 0
    failure.value = errorText(error)
  } finally {
    if (request === listRequest) busy.value = false
  }
}
async function loadDevices() {
  devices.value = await allPages('devices/')
}
async function lookups() {
  const [, staff, sites] = await Promise.all([loadDevices(), api.get('people/'), allPages('stations/')])
  people.value = staff.data
  stations.value = sites
}
let sourceRequest = 0
async function loadOrderSources() {
  const request = ++sourceRequest
  delete form.task
  delete form.alert
  eligibleAlerts.value = []
  eligibleTasks.value = []
  const params: Record<string, number> = {}
  if (form.device) params.device = form.device
  try {
    const [alerts, tasks] = await Promise.all([
      allPages('alerts/', { ...params, status: 'confirmed' }),
      allPages('tasks/', { ...params, dispatchable: 1 }),
    ])
    if (request !== sourceRequest) return
    eligibleAlerts.value = alerts.filter(row => row.device_active)
    eligibleTasks.value = tasks
  } catch (e) { if (request === sourceRequest) ElMessage.error(errorText(e)) }
}
function onSelect(key: string) {
  if (formKind.value !== 'orders' || preset.alert || preset.task) return
  if (key === 'device') void loadOrderSources()
  if (key === 'source_type') { delete form.task; delete form.alert }
  if (key === 'alert') form.device = eligibleAlerts.value.find(row => row.id === form.alert)?.device_id
  if (key === 'task') form.device = eligibleTasks.value.find(row => row.id === form.task)?.device
}
function stationNames(ids: number[]) { return ids.map(id => stations.value.find(s => s.id === id)?.name || String(id)).join('、') || '未分配' }
async function openForm(target = kind.value, row?: Row, source?: Row) {
  try {
    await lookups()
    Object.keys(form).forEach(k => delete form[k]); Object.keys(preset).forEach(k => delete preset[k])
    formKind.value = target; editId.value = row?.id || null
    Object.assign(form, { status: 'assigned', is_active: true, role: 'inspector', stations: [], period_days: 7, source_type: 'alert', checklist_text: '外观状态\n油位观察\n异常声响\n渗漏观察', due_date: businessDate(), next_due: businessDate() }, row || {})
    if (row?.checklist) form.checklist_text = row.checklist.join('\n')
    if (source) { Object.assign(preset, source); Object.assign(form, source) }
    if (target === 'orders') form.request_id = Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-')
    if (target === 'orders' && !source) await loadOrderSources()
    editing.value = true
  } catch (e) { ElMessage.error(errorText(e)) }
}
async function save() {
  if (saving.value) return
  for (const field of fields.value) if (field.required && (form[field.key] == null || form[field.key] === '')) { ElMessage.warning(`请填写${field.label}`); return }
  const body: Row = { ...preset }
  for (const field of fields.value) body[field.key] = form[field.key]
  if (body.checklist_text != null) { body.checklist = String(body.checklist_text).split('\n').map(v => v.trim()).filter(Boolean); delete body.checklist_text }
  if (formKind.value === 'orders') { body.request_id = form.request_id; delete body.source_type; if (body.alert) delete body.task; else delete body.alert }
  if (editId.value && !body.password) delete body.password
  if (formKind.value === 'devices' && !body.commissioned_on) body.commissioned_on = null
  saving.value = true
  try {
    const saved = editId.value
      ? await api.patch(`${formKind.value}/${editId.value}/`, body)
      : await api.post(`${formKind.value}/`, body)
    editing.value = false; ElMessage.success('已保存')
    if (formKind.value === 'orders' && !editId.value) {
      await router.push('/orders/' + saved.data.id)
      return
    }
    if (detailOpen.value && route.params.recordId) { closeDetails(); return }
    detailOpen.value = false; await load()
  } catch (e) { ElMessage.error(errorText(e)) } finally { saving.value = false }
}
async function details(row: Row) {
  const request = ++detailRequest
  const section = kind.value
  try {
    const record = section === 'audits' ? row : (await api.get(`${section}/${row.id}/`)).data
    if (request !== detailRequest) return
    selected.value = record
    detailOpen.value = true; attached.value = []; if (photoUrl.value) URL.revokeObjectURL(photoUrl.value); photoUrl.value = ''
    if (section === 'tasks' || section === 'orders') {
      const response = await api.get(`attachments/${section === 'tasks' ? 'task' : 'order'}/${row.id}/`)
      if (request === detailRequest) attached.value = response.data
    }
  } catch (e) {
    if (request !== detailRequest) return
    ElMessage.error(errorText(e))
    if (!detailOpen.value && route.params.recordId) closeDetails()
  }
}
function closeDetails() {
  detailRequest++
  detailOpen.value = false
  if (route.params.recordId && route.path === entryPath) {
    void router.replace({ path: '/' + kind.value, query: route.query })
  }
}
const actionLabels: Row = { assign: '分派任务', start: '开始执行', submit: '提交结果', approve: '复核通过', return: '退回补充', cancel: '取消', confirm: '确认提醒', false_positive: '标记误报', no_action: '记录后结束' }
const actions = computed(() => {
  const row = selected.value
  if (!row) return []
  if (kind.value === 'alerts') {
    if (!manager.value) return []
    if (row.status === 'new') return ['confirm', 'false_positive', 'no_action']
    return row.status === 'confirmed' && !row.device_active && !row.order_id ? ['false_positive', 'no_action'] : []
  }
  if (!['tasks', 'orders'].includes(kind.value)) return []
  if (manager.value) return row.status === 'draft' ? ['assign', 'cancel'] : row.status === 'review' ? ['approve', 'return'] : ['assigned', 'running'].includes(row.status) ? ['cancel'] : []
  return row.status === 'assigned' ? ['start'] : row.status === 'running' ? ['submit'] : []
})
function startAction(act: string) { operation.value = act; actionNote.value = ''; Object.keys(checks).forEach(k => delete checks[k]); selected.value?.checklist?.forEach((item: string) => checks[item] = ''); actionOpen.value = true }
async function submitAction() {
  if (!actionNote.value.trim()) { ElMessage.warning('请填写操作说明'); return }
  saving.value = true
  try { const { data } = await api.post(`${kind.value}/${selected.value!.id}/transition/`, { action: operation.value, note: actionNote.value, checks }); selected.value = data; actionOpen.value = false; ElMessage.success('状态已更新'); await load() }
  catch (e) { ElMessage.error(errorText(e)) } finally { saving.value = false }
}
async function generate(row: Row) { try { const { data } = await api.post(`plans/${row.id}/generate/`); ElMessage.success(`生成 ${data.created} 项到期任务`); await load() } catch (e) { ElMessage.error(errorText(e)) } }
async function upload(event: Event) {
  const input = event.target as HTMLInputElement, file = input.files?.[0]
  if (!file) return
  const payload = new FormData(); payload.append('file', file)
  try { await api.post(`attachments/${kind.value === 'tasks' ? 'task' : 'order'}/${selected.value!.id}/`, payload); ElMessage.success('照片已上传'); await details(selected.value!) }
  catch (e) { ElMessage.error(errorText(e)) } finally { input.value = '' }
}
async function viewPhoto(id: number) { try { const { data } = await api.get(`attachment/${id}/`, { responseType: 'blob' }); if (photoUrl.value) URL.revokeObjectURL(photoUrl.value); photoUrl.value = URL.createObjectURL(data) } catch (e) { ElMessage.error(errorText(e)) } }
async function exportRows() {
  exporting.value = true
  try {
    await download('export/', `${route.meta.title}.csv`, { kind: kind.value, ...recordParams() })
    ElMessage.success('已导出符合条件的全部记录')
  } catch (error) {
    ElMessage.error(errorText(error) || '导出失败，请刷新后重试')
  } finally {
    exporting.value = false
  }
}
watch(() => route.query, params => {
  if (route.path !== entryPath || !filterable.value) return
  for (const key of Object.keys(filter) as Array<keyof typeof filter>) {
    const value = params[key]
    filter[key] = typeof value === 'string' ? value : ''
  }
  page.value = 1
  void load()
}, { immediate: true })
onMounted(() => {
  if (filterable.value) void loadDevices().catch(e => ElMessage.error(errorText(e)))
  else void load()
  if (kind.value === 'users') void lookups().catch(e => ElMessage.error(errorText(e)))
  if (route.params.recordId) void details({ id: route.params.recordId })
})
onBeforeUnmount(() => {
  listRequest++
  detailRequest++
  if (photoUrl.value) URL.revokeObjectURL(photoUrl.value)
})
</script>
<template>
  <div class="page-heading">
    <div><h1>{{ route.meta.title }}</h1><p>{{ subtitles[kind] }}</p></div>
    <div class="heading-actions">
      <el-button v-if="admin && kind === 'users'" :icon="Download" :loading="exporting" @click="exportRows">导出账号授权</el-button>
      <el-button v-if="filterable" :icon="Download" :loading="exporting" :disabled="busy || !!failure || !total" @click="exportRows">
        导出记录
      </el-button>
      <el-button v-if="canCreate" type="primary" :icon="Plus" @click="openForm()">
        {{ kind === 'orders' ? '创建工单' : '新增' + String(route.meta.title).replace('与授权', '').replace('管理', '') }}
      </el-button>
    </div>
  </div>
  <section class="panel record-panel">
    <div class="table-toolbar">
      <div class="toolbar-left">
        <strong>{{ route.meta.title }}</strong><span class="count-pill">{{ total }}</span>
        <el-input v-if="kind === 'devices'" v-model="query" :prefix-icon="Search" clearable
          placeholder="搜索设备名称或编号" style="width:240px" @keyup.enter="page = 1; load()" @clear="page = 1; load()" />
      </div>
      <el-button :icon="Refresh" text :loading="busy" @click="load">刷新</el-button>
    </div>
    <div v-if="filterable" class="record-filters">
      <el-select v-model="filter.device" clearable filterable aria-label="筛选设备" placeholder="全部设备"
        class="device-filter" @change="applyFilters">
        <el-option v-for="device in devices" :key="device.id" :value="String(device.id)"
          :label="device.name + ' · ' + device.code" />
      </el-select>
      <el-select v-model="filter.status" clearable aria-label="筛选状态" placeholder="全部状态"
        class="status-filter" @change="applyFilters">
        <el-option v-for="option in statusOptions" :key="option.value" :value="option.value" :label="option.label" />
      </el-select>
      <div class="filter-dates">
        <span>{{ dateLabel }}</span>
        <input v-model="filter.date_from" type="date" :aria-label="dateLabel + '起始日'" :max="filter.date_to" @change="applyFilters">
        <span>至</span>
        <input v-model="filter.date_to" type="date" :aria-label="dateLabel + '结束日'" :min="filter.date_from" @change="applyFilters">
      </div>
      <el-button text @click="clearFilters">清空筛选</el-button>
    </div>
    <el-alert v-if="failure" :title="failure" type="error" show-icon :closable="false" />
    <el-table v-loading="busy" :data="rows" stripe empty-text="当前范围内暂无记录" @row-dblclick="details"><el-table-column label="序号" width="70"><template #default="{ $index }"><span class="row-index">{{ String((page - 1) * 30 + $index + 1).padStart(2, '0') }}</span></template></el-table-column><el-table-column v-for="column in columns" :key="column.prop" :label="column.label" :width="column.width" :min-width="column.min"><template #default="{ row }"><StatusTag v-if="column.prop === 'status'" :status="row.status" :label="row.status_label" /><span v-else-if="column.prop === 'is_active'" class="status-tag" :class="row.is_active ? 'success' : 'info'"><i></i>{{ row.is_active ? '已启用' : '已停用' }}</span><span v-else-if="column.prop === 'stations'">{{ stationNames(row.stations) }}</span><span v-else-if="column.prop === 'created_at'">{{ formatTime(row.created_at) }}</span><span v-else-if="['value', 'threshold'].includes(column.prop)">{{ number(row[column.prop]) }}</span><strong v-else-if="['name', 'title', 'username'].includes(column.prop)" class="table-primary">{{ row[column.prop] }}</strong><span v-else>{{ row[column.prop] || '—' }}</span></template></el-table-column><el-table-column label="操作" :width="filterable ? 82 : 136" fixed="right"><template #default="{ row }"><el-button link type="primary" @click="details(row)">详情 <el-icon><ArrowRight /></el-icon></el-button><el-button v-if="(admin && ['devices', 'users', 'stations'].includes(kind)) || (manager && kind === 'plans')" link @click="openForm(kind, row)">编辑</el-button><el-button v-if="kind === 'plans'" link @click="generate(row)">生成</el-button></template></el-table-column></el-table>
    <div class="table-bottom"><span>共 {{ total }} 条记录 · 按当前账号授权范围显示</span><el-pagination v-model:current-page="page" :page-size="30" :total="total" :pager-count="5" layout="prev, pager, next" @current-change="load" /></div>
  </section>
  <p v-if="kind === 'alerts'" class="page-note">当前与预测提醒分别记录；阈值为演示参数，数值使用原始 OT 尺度，不能作为设备安全标准。</p>
  <el-dialog v-model="editing" :title="(editId ? '编辑' : '新建') + ({ devices: '设备档案', tasks: '巡检任务', plans: '巡检计划', orders: '处理工单', users: '业务账号', stations: '站房' } as any)[formKind]" width="580px" destroy-on-close>
    <el-alert v-if="formKind === 'orders' && (preset.alert || preset.task)" :title="`来源：${preset.alert ? '已确认提醒 #' + preset.alert : '巡检任务 #' + preset.task}`" type="info" :closable="false" />
    <el-form label-position="top" @submit.prevent="save"><div class="form-grid"><el-form-item v-for="field in fields" :key="field.key" :label="field.label" :required="field.required" :class="{ 'form-wide': ['textarea', 'multiselect'].includes(field.type || '') }"><el-select v-if="['select', 'multiselect'].includes(field.type || '')" v-model="form[field.key]" @change="onSelect(field.key)" :disabled="field.key === 'device' && !!(preset.task || preset.alert)" :multiple="field.type === 'multiselect'" filterable placeholder="请选择" class="full-width"><el-option v-for="option in field.options" :key="String(option.value)" :label="option.label" :value="option.value" /></el-select><el-date-picker v-else-if="field.type === 'date'" v-model="form[field.key]" type="date" value-format="YYYY-MM-DD" class="full-width" /><el-input-number v-else-if="field.type === 'number'" v-model="form[field.key]" :min="1" :max="365" /><el-switch v-else-if="field.type === 'switch'" v-model="form[field.key]" /><el-input v-else v-model="form[field.key]" :type="field.type === 'textarea' ? 'textarea' : field.type === 'password' ? 'password' : 'text'" :rows="4" :show-password="field.type === 'password'" :maxlength="field.type === 'textarea' ? 3000 : field.key === 'installation_location' ? 150 : 100" /></el-form-item></div></el-form>
    <template #footer><el-button @click="editing = false">取消</el-button><el-button type="primary" :loading="saving" @click="save">保存</el-button></template>
  </el-dialog>
  <el-drawer :model-value="detailOpen" @update:model-value="(visible: boolean) => { if (!visible) closeDetails() }" :title="String(route.meta.title) + '详情'" size="560px" destroy-on-close><template v-if="selected"><div class="detail-title"><span class="eyebrow">RECORD / #{{ selected.id }}</span><h2>{{ selected.title || selected.name || selected.device_name || selected.display_name || selected.action }}</h2><StatusTag v-if="selected.status" :status="selected.status" :label="selected.status_label" /></div><el-descriptions :column="1" border><el-descriptions-item v-for="column in columns" :key="column.prop" :label="column.label">{{ column.prop === 'created_at' ? formatTime(selected[column.prop]) : column.prop === 'status' ? selected.status_label : column.prop === 'stations' ? stationNames(selected.stations) : column.prop === 'is_active' ? (selected.is_active ? '启用' : '停用') : selected[column.prop] ?? '—' }}</el-descriptions-item>
        <template v-if="kind === 'devices'">
          <el-descriptions-item label="安装位置">{{ selected.installation_location || '未填写' }}</el-descriptions-item>
          <el-descriptions-item label="设备型号">{{ selected.model_name || '未填写' }}</el-descriptions-item>
          <el-descriptions-item label="投运日期">{{ selected.commissioned_on || '未填写' }}</el-descriptions-item>
        </template>
        <el-descriptions-item v-if="selected.description" label="说明">{{ selected.description }}</el-descriptions-item><el-descriptions-item v-if="selected.notes || selected.note" label="处理说明">{{ selected.notes || selected.note }}</el-descriptions-item><el-descriptions-item v-if="selected.replay_batch" label="回放批次">{{ selected.replay_batch }}</el-descriptions-item><el-descriptions-item v-if="selected.trigger_count" label="累计触发">{{ selected.trigger_count }} 次</el-descriptions-item>
        <el-descriptions-item v-if="kind === 'alerts' && selected.model_name" label="触发模型">{{ selected.model_name }}</el-descriptions-item>
        <el-descriptions-item v-if="kind === 'alerts' && !selected.device_active" label="设备状态">已停用，无法派工</el-descriptions-item>
        <el-descriptions-item v-if="kind === 'alerts' && selected.resolution" label="结束原因">{{ resolutionLabels[selected.resolution] || selected.resolution }}</el-descriptions-item>
        <el-descriptions-item v-if="kind === 'alerts' && manager && selected.order_id" label="关联工单">
          <RouterLink :to="'/orders/' + selected.order_id">处理工单 #{{ selected.order_id }}</RouterLink>
        </el-descriptions-item>
        <el-descriptions-item v-if="kind === 'orders' && selected.alert" label="工单来源">
          <RouterLink :to="'/alerts/' + selected.alert">异常提醒 #{{ selected.alert }}</RouterLink>
        </el-descriptions-item>
        <el-descriptions-item v-if="kind === 'orders' && selected.task" label="工单来源">
          <RouterLink v-if="manager" :to="'/tasks/' + selected.task">巡检任务 #{{ selected.task }}</RouterLink>
          <span v-else>巡检任务 #{{ selected.task }}</span>
        </el-descriptions-item>
      </el-descriptions>
      <DeviceHistory v-if="kind === 'devices' && !admin" :key="selected.id" :device-id="selected.id" />
      <AlertEvidence v-if="kind === 'alerts'" :key="selected.id" :alert-id="selected.id" :rule-id="selected.rule" :closed="selected.status === 'closed'" />
      <div v-if="selected.checklist" class="detail-section"><h3>检查项目</h3><div class="checklist-tags"><el-tag v-for="item in selected.checklist" :key="item" type="info">{{ item }}</el-tag></div></div>
      <div v-if="selected.submissions?.length" class="detail-section"><h3>提交记录</h3><article v-for="submission in selected.submissions" :key="submission.id" class="submission"><strong>{{ submission.author }} <small>{{ formatTime(submission.created_at) }}</small></strong><p>{{ submission.note }}</p><div class="checklist-tags"><el-tag v-for="(value, item) in submission.checks" :key="item" :type="value === 'issue' ? 'warning' : 'info'">{{ item }}：{{ ({ pass: '正常', issue: '发现问题', na: '不适用' } as any)[String(value)] }}</el-tag></div></article></div>
      <div v-if="selected.logs?.length" class="detail-section"><h3>处理时间线</h3><el-timeline><el-timeline-item v-for="entry in selected.logs" :key="entry.id" :timestamp="formatTime(entry.created_at)" placement="top"><strong>{{ entry.author }} · {{ actionLabels[entry.action] || '派发工单' }}</strong><p>{{ entry.note }}</p></el-timeline-item></el-timeline></div>
      <div v-if="selected.detail" class="detail-section"><h3>变更记录</h3><pre class="json-detail">{{ JSON.stringify(selected.detail, null, 2) }}</pre></div>
      <div v-if="['tasks', 'orders'].includes(kind)" class="detail-section"><div class="panel-heading"><h3>检查照片</h3><el-button v-if="!manager && selected.status === 'running'" :icon="Upload" @click="fileInput?.click()">上传照片</el-button></div><input ref="fileInput" type="file" accept="image/png,image/jpeg" hidden @change="upload"><p v-if="!attached.length" class="muted">暂无附件。支持不超过3MB的PNG或JPEG图片。</p><el-button v-for="file in attached" :key="file.id" link type="primary" @click="viewPhoto(file.id)">{{ file.original_name }}</el-button><img v-if="photoUrl" :src="photoUrl" class="attachment-photo" alt="巡检照片"></div>
      <div class="detail-actions"><el-button v-for="act in actions" :key="act" :type="['start', 'submit', 'approve', 'confirm'].includes(act) ? 'primary' : 'default'" @click="startAction(act)">{{ actionLabels[act] }}</el-button><el-button v-if="manager && kind === 'alerts' && selected.status === 'confirmed' && selected.device_active" type="primary" @click="openForm('orders', undefined, { alert: selected.id, device: selected.device_id, title: selected.device_name + '油温风险核查' })">创建处理工单</el-button><el-button v-if="manager && kind === 'tasks' && selected.device_active && ['review', 'completed'].includes(selected.status)" type="primary" plain @click="openForm('orders', undefined, { task: selected.id, device: selected.device, title: selected.title + '问题处理' })">创建处理工单</el-button></div>
    </template></el-drawer>
  <el-dialog v-model="actionOpen" :title="actionLabels[operation]" width="520px"><el-form label-position="top"><template v-if="kind === 'tasks' && operation === 'submit'"><el-form-item v-for="item in selected?.checklist || []" :key="item" :label="item" required><el-radio-group v-model="checks[item]"><el-radio value="pass">正常</el-radio><el-radio value="issue">发现问题</el-radio><el-radio value="na">不适用</el-radio></el-radio-group></el-form-item></template><el-form-item label="操作说明" required><el-input v-model="actionNote" type="textarea" :rows="4" maxlength="3000" placeholder="记录检查结果、复核意见或处理原因" /></el-form-item></el-form><template #footer><el-button @click="actionOpen = false">取消</el-button><el-button type="primary" :loading="saving" @click="submitAction">{{ operation === 'confirm' ? '确认提醒' : '确认' + actionLabels[operation] }}</el-button></template></el-dialog>
</template>
