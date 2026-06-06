<template>
  <el-container class="layout">
    <el-aside width="200px" class="sidebar">
      <div class="logo">管理后台</div>
      <el-menu :default-active="$route.path" router>
        <el-menu-item index="/admin/dashboard"><el-icon><DataLine /></el-icon><span>数据看板</span></el-menu-item>
        <el-menu-item index="/admin/over-enroll">
          <el-icon><Warning /></el-icon>
          <span>超选异常处理</span>
          <el-badge v-if="overEnrollCount > 0" :value="overEnrollCount" :max="99" class="menu-badge" />
        </el-menu-item>
        <el-menu-item index="/admin/users"><el-icon><User /></el-icon><span>用户管理</span></el-menu-item>
        <el-menu-item index="/admin/courses"><el-icon><Collection /></el-icon><span>课程管理</span></el-menu-item>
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
const overEnrollCount = ref(0)
let timer = null

const loadOverEnrollCount = async () => {
  try {
    const list = await request.get('/admin/over-enroll-courses')
    overEnrollCount.value = list.reduce((sum, c) => sum + c.overflow_count, 0)
  } catch {}
}

const logout = () => {
  userStore.logout()
  router.push('/login')
}

onMounted(() => {
  loadOverEnrollCount()
  timer = setInterval(loadOverEnrollCount, 30000)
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
