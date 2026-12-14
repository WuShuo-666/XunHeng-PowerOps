import { createRouter, createWebHistory } from 'vue-router'
import { useAuth } from './store'
import { hasSession } from './api'
import Login from './views/Login.vue'
import Dashboard from './views/Dashboard.vue'
import Records from './views/Records.vue'
import DataLab from './views/DataLab.vue'
import Reports from './views/Reports.vue'

export const router = createRouter({ history: createWebHistory(), routes: [
  { path: '/login', component: Login, meta: { title: '登录' } },
  { path: '/', component: Dashboard, meta: { title: '运行概览' } },
  { path: '/devices', component: Records, meta: { title: '设备档案', kind: 'devices' } },
  { path: '/tasks/:recordId(\\d+)?', component: Records, meta: { title: '巡检任务', kind: 'tasks', roles: ['manager', 'inspector'] } },
  { path: '/plans', component: Records, meta: { title: '巡检计划', kind: 'plans', roles: ['manager'] } },
  { path: '/data', component: DataLab, meta: { title: '运行数据与预测', roles: ['manager', 'inspector'] } },
  { path: '/alerts/:recordId(\\d+)?', component: Records, meta: { title: '异常提醒', kind: 'alerts', roles: ['manager', 'inspector'] } },
  { path: '/orders/:recordId(\\d+)?', component: Records, meta: { title: '处理工单', kind: 'orders', roles: ['manager', 'inspector'] } },
  { path: '/reports', component: Reports, meta: { title: '统计与实验', roles: ['manager', 'inspector'] } },
  { path: '/users', component: Records, meta: { title: '账号与授权', kind: 'users', roles: ['admin'] } },
  { path: '/stations', component: Records, meta: { title: '站房管理', kind: 'stations', roles: ['admin'] } },
  { path: '/audit', component: Records, meta: { title: '操作记录', kind: 'audits' } },
  { path: '/:pathMatch(.*)*', redirect: '/' },
] })
router.beforeEach(async to => {
  const auth = useAuth()
  if (to.path === '/login') return true
  if (!hasSession()) return '/login'
  if (!auth.profile) { try { await auth.load() } catch { auth.expire(); return '/login' } }
  const roles = to.meta.roles as string[] | undefined
  if (roles && !roles.includes(auth.profile!.role)) return '/'
  return true
})
