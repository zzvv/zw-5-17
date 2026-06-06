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

const router = useRouter()
const userStore = useUserStore()
const unreadCount = ref(0)
let timer = null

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
  timer = setInterval(loadUnreadCount, 30000)
})
onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<style scoped>
.layout { min-height: 100vh; }
.sidebar { background: #fff; border-right: 1px solid #e4e7ed; }
.logo { height: 60px; display: flex; align-items: center; justify-content: center; font-size: 18px; font-weight: bold; color: #667eea; border-bottom: 1px solid #e4e7ed; }
.header { display: flex; justify-content: flex-end; align-items: center; gap: 15px; background: #fff; box-shadow: 0 1px 4px rgba(0,0,0,0.05); }
.menu-badge { margin-left: 6px; }
</style>
