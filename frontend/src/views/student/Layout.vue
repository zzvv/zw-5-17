<template>
  <el-container class="layout">
    <el-aside width="200px" class="sidebar">
      <div class="logo">选课系统</div>
      <el-menu :default-active="$route.path" router>
        <el-menu-item index="/student/courses"><el-icon><Collection /></el-icon><span>可选课程</span></el-menu-item>
        <el-menu-item index="/student/my-courses"><el-icon><Notebook /></el-icon><span>我的课程</span></el-menu-item>
        <el-menu-item index="/student/notifications">
          <el-icon><Bell /></el-icon>
          <span>消息通知</span>
          <el-badge v-if="unreadCount > 0" :value="unreadCount" :max="99" class="menu-badge" />
        </el-menu-item>
        <el-menu-item index="/student/grades"><el-icon><TrendCharts /></el-icon><span>成绩查询</span></el-menu-item>
        <el-menu-item index="/student/transcript"><el-icon><Document /></el-icon><span>成绩单</span></el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <span>{{ userStore.realName }}</span>
        <span class="ws-status">
          <el-badge :is-dot="true" :type="wsConnected ? 'success' : 'info'" />
          <span class="ws-text">{{ wsConnected ? '实时连接' : '连接中...' }}</span>
        </span>
        <el-button link type="danger" @click="logout">退出</el-button>
      </el-header>
      <el-main><router-view /></el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '../../stores/user'
import request from '../../api/request'
import wsService, { WS_EVENTS } from '../../api/ws'

const router = useRouter()
const userStore = useUserStore()
const unreadCount = ref(0)
const wsConnected = ref(false)

let offNotification = null
let offConnected = null
let offDisconnected = null

const loadUnreadCount = async () => {
  try {
    const res = await request.get('/enrollments/notifications/unread-count')
    unreadCount.value = res.unread_count || 0
  } catch {}
}

const logout = () => {
  userStore.logout()
  router.push('/login')
}

onMounted(() => {
  loadUnreadCount()
  wsConnected.value = wsService.isConnected()

  offNotification = wsService.on(WS_EVENTS.NOTIFICATION_RECEIVED, () => {
    unreadCount.value += 1
  })
  offConnected = wsService.on('_connected', () => {
    wsConnected.value = true
    loadUnreadCount()
  })
  offDisconnected = wsService.on('_disconnected', () => {
    wsConnected.value = false
  })
})

onUnmounted(() => {
  if (offNotification) offNotification()
  if (offConnected) offConnected()
  if (offDisconnected) offDisconnected()
})
</script>

<style scoped>
.layout { min-height: 100vh; }
.sidebar { background: #fff; border-right: 1px solid #e4e7ed; }
.logo { height: 60px; display: flex; align-items: center; justify-content: center; font-size: 18px; font-weight: bold; color: #667eea; border-bottom: 1px solid #e4e7ed; }
.header { display: flex; justify-content: flex-end; align-items: center; gap: 15px; background: #fff; box-shadow: 0 1px 4px rgba(0,0,0,0.05); }
.menu-badge { margin-left: 6px; }
.ws-status { display: flex; align-items: center; gap: 6px; }
.ws-text { font-size: 12px; color: #909399; }
</style>
