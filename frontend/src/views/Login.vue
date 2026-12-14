<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Right, User, Lock } from '@element-plus/icons-vue'
import { api, errorText } from '../api'
import { useAuth } from '../store'
const auth = useAuth(), router = useRouter()
const username = ref(''), password = ref(''), busy = ref(false), demo = ref(false), error = ref('')
onMounted(async () => { try { demo.value = (await api.get('health/')).data.demo } catch { error.value = '服务暂不可用，请确认后端已启动' } })
function choose(name: string) { username.value = name; password.value = 'local-demo-only'; error.value = '' }
async function submit() {
  if (!username.value || !password.value) { error.value = '请输入账号和密码'; return }
  busy.value = true; error.value = ''
  try { await auth.login(username.value, password.value); ElMessage.success('欢迎进入巡衡工作台'); router.replace('/') }
  catch (e) { error.value = errorText(e) } finally { busy.value = false }
}
</script>
<template>
  <div class="login-page">
    <section class="login-story">
      <div class="brand"><span class="brand-mark">ϟ</span><span>巡衡<small>POWER OPERATIONS</small></span></div>
      <div class="story-copy"><span class="eyebrow">连接数据与每一次巡检</span><h1>让设备状态可见，<br>让每次处置有迹可循。</h1><p>从油温趋势到现场检查，以清晰的工作流程<br>连接设备、人员与运行数据。</p></div>
      <svg class="grid-illustration" viewBox="0 0 600 240" aria-hidden="true"><defs><pattern id="grid" width="30" height="30" patternUnits="userSpaceOnUse"><path d="M 30 0 L 0 0 0 30" fill="none" stroke="#30484e" stroke-width=".6"/></pattern></defs><rect width="600" height="240" fill="url(#grid)"/><path d="M40 160H150V70H300V160H470V100H570" stroke="#7dd5b8" stroke-width="2" fill="none"/><path d="M300 160V210M150 70V25M470 160V210" stroke="#617c80" stroke-width="2"/><circle cx="150" cy="70" r="8" fill="#122b31" stroke="#b8e6d8" stroke-width="2"/><circle cx="300" cy="160" r="8" fill="#122b31" stroke="#b8e6d8" stroke-width="2"/><circle cx="470" cy="160" r="8" fill="#122b31" stroke="#b8e6d8" stroke-width="2"/><rect x="238" y="40" width="124" height="55" rx="8" fill="#203d43" stroke="#45666b"/><text x="300" y="64" text-anchor="middle" fill="#b9d5d0" font-size="11">设备 · 数据 · 运维</text><path d="M255 80l12-5 12 3 12-11 12 8 12-3 12 5 17-8" fill="none" stroke="#8ad9ba" stroke-width="2"/></svg>
      <div class="story-bottom">配电变压器巡检与异常预警系统<span>XunHeng PowerOps</span></div>
    </section>
    <section class="login-panel"><div class="login-card"><span class="eyebrow">欢迎回来</span><h2>登录运维工作台</h2><p class="muted">使用分配给你的账号继续工作</p><el-alert v-if="error" :title="error" type="error" :closable="false" show-icon />
      <el-form @submit.prevent="submit" label-position="top"><el-form-item label="账号"><el-input v-model="username" :prefix-icon="User" placeholder="请输入账号" size="large" autocomplete="username" /></el-form-item><el-form-item label="密码"><el-input v-model="password" :prefix-icon="Lock" type="password" show-password placeholder="请输入密码" size="large" autocomplete="current-password" /></el-form-item><el-button type="primary" size="large" native-type="submit" :loading="busy" class="login-button">进入工作台 <el-icon><Right /></el-icon></el-button></el-form>
      <div v-if="demo" class="demo-accounts"><span>选择演示身份</span><div><el-button @click="choose('manager')">运维负责人</el-button><el-button @click="choose('inspector')">巡检人员</el-button><el-button @click="choose('admin')">系统管理员</el-button></div><p>使用公开 ETT 历史数据与模拟设备档案。<br>不同身份拥有不同的数据范围与操作权限。</p></div>
    </div></section>
  </div>
</template>
