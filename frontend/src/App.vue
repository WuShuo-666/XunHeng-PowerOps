<script setup lang="ts">
import { computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { DataBoard, Box, List, Calendar, TrendCharts, Bell, Tickets, PieChart, User, OfficeBuilding, Clock, SwitchButton, ArrowRight } from '@element-plus/icons-vue'
import { useAuth } from './store'
const route = useRoute(), router = useRouter(), auth = useAuth()
const links = [
  { to: '/', label: '运行概览', icon: DataBoard, roles: ['admin', 'manager', 'inspector'] },
  { to: '/devices', label: '设备档案', icon: Box, roles: ['admin', 'manager', 'inspector'] },
  { to: '/tasks', label: '巡检任务', icon: List, roles: ['manager', 'inspector'] },
  { to: '/plans', label: '巡检计划', icon: Calendar, roles: ['manager'] },
  { to: '/data', label: '运行数据与预测', icon: TrendCharts, roles: ['manager', 'inspector'] },
  { to: '/alerts', label: '异常提醒', icon: Bell, roles: ['manager', 'inspector'] },
  { to: '/orders', label: '处理工单', icon: Tickets, roles: ['manager', 'inspector'] },
  { to: '/reports', label: '统计与实验', icon: PieChart, roles: ['manager', 'inspector'] },
  { to: '/users', label: '账号与授权', icon: User, roles: ['admin'] },
  { to: '/stations', label: '站房管理', icon: OfficeBuilding, roles: ['admin'] },
  { to: '/audit', label: '操作记录', icon: Clock, roles: ['admin', 'manager', 'inspector'] },
]
const visible = computed(() => links.filter(x => x.roles.includes(auth.profile?.role || '')))
function isCurrentSection(path: string) {
  return route.path === path || route.path.startsWith(path + '/')
}
async function logout() { await auth.logout(); router.replace('/login') }
function expired() { auth.expire(); router.replace('/login') }
onMounted(() => window.addEventListener('power-expired', expired))
onUnmounted(() => window.removeEventListener('power-expired', expired))
</script>
<template>
  <RouterView v-if="route.path === '/login'" />
  <div v-else class="app-shell">
    <aside class="sidebar">
      <RouterLink to="/" class="brand"><span class="brand-mark">ϟ</span><span>巡衡<small>POWER OPERATIONS</small></span></RouterLink>
      <div class="sidebar-section">运维工作空间</div>
      <nav><RouterLink v-for="link in visible" :key="link.to" :to="link.to" :class="{ selected: isCurrentSection(link.to) }"><el-icon><component :is="link.icon" /></el-icon>{{ link.label }}<span v-if="isCurrentSection(link.to)" class="nav-dot"></span></RouterLink></nav>
      <div class="sidebar-foot"><span class="live-dot"></span>配电设备运维系统<small>巡检 · 分析 · 处置</small></div>
    </aside>
    <div class="main-shell">
      <header class="topbar"><div class="breadcrumb">工作空间 <el-icon><ArrowRight /></el-icon><strong>{{ route.meta.title }}</strong></div><div class="topbar-right"><span v-if="auth.profile?.demo" class="demo-pill">公开数据 · 模拟场景</span><span class="avatar">{{ auth.profile?.name.slice(0, 1) }}</span><div class="user-name">{{ auth.profile?.name }}<small>{{ auth.profile?.role_label }}</small></div><el-button text :icon="SwitchButton" aria-label="退出登录" @click="logout" /></div></header>
      <main><RouterView :key="route.path + ':' + auth.generation" /></main>
      <footer class="app-footer">巡衡 / 配电变压器巡检与异常预警 <span>历史回放辅助演示，预警需由人员确认</span></footer>
    </div>
  </div>
</template>
