<template>
  <div>
    <h2>数据看板</h2>
    <el-alert
      v-if="overEnrollCourses.length > 0"
      type="error"
      show-icon
      :closable="false"
      style="margin: 20px 0"
    >
      <template #title>
        <div class="alert-title">
          <span>检测到 <b>{{ overEnrollCourses.length }}</b> 门课程出现超选，共超选 <b>{{ totalOverflow }}</b> 人</span>
          <el-button type="danger" size="small" @click="$router.push('/admin/over-enroll')">立即处理</el-button>
        </div>
      </template>
      <div v-for="c in overEnrollCourses" :key="c.course_id" class="alert-detail">
        · {{ c.course_name }}（{{ c.course_code }}）：超出 {{ c.overflow_count }} 人
      </div>
    </el-alert>
    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="6"><el-card><div class="stat-label">学生数</div><div class="stat-value">{{ stats.student_count }}</div></el-card></el-col>
      <el-col :span="6"><el-card><div class="stat-label">教师数</div><div class="stat-value">{{ stats.teacher_count }}</div></el-card></el-col>
      <el-col :span="6"><el-card><div class="stat-label">课程数</div><div class="stat-value">{{ stats.course_count }}</div></el-card></el-col>
      <el-col :span="6"><el-card><div class="stat-label">选课数</div><div class="stat-value">{{ stats.enrollment_count }}</div></el-card></el-col>
    </el-row>
    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="6"><el-card><div class="stat-label">今日选课</div><div class="stat-value">{{ stats.today_enrollments }}</div></el-card></el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import request from '../../api/request'
import wsService, { WS_EVENTS } from '../../api/ws'

const stats = ref({})
const overEnrollCourses = ref([])
const totalOverflow = computed(() => overEnrollCourses.value.reduce((s, c) => s + c.overflow_count, 0))

let offStatsUpdated = null
let offOverEnrollUpdated = null
let offEnrollmentChanged = null
let offConnected = null

const loadStats = async () => {
  try { stats.value = await request.get('/admin/stats') } catch {}
}
const loadOverEnroll = async () => {
  try { overEnrollCourses.value = await request.get('/admin/over-enroll-courses') } catch {}
}

const loadAll = () => {
  loadStats()
  loadOverEnroll()
}

onMounted(() => {
  loadAll()

  offStatsUpdated = wsService.on(WS_EVENTS.STATS_UPDATED, loadStats)
  offOverEnrollUpdated = wsService.on(WS_EVENTS.OVER_ENROLL_UPDATED, loadOverEnroll)
  offEnrollmentChanged = wsService.on(WS_EVENTS.ENROLLMENT_CHANGED, loadAll)
  offConnected = wsService.on('_connected', loadAll)
})

onUnmounted(() => {
  if (offStatsUpdated) offStatsUpdated()
  if (offOverEnrollUpdated) offOverEnrollUpdated()
  if (offEnrollmentChanged) offEnrollmentChanged()
  if (offConnected) offConnected()
})
</script>

<style scoped>
.stat-label { font-size: 14px; color: #666; margin-bottom: 10px; }
.stat-value { font-size: 28px; font-weight: bold; color: #667eea; }
.alert-title { display: flex; justify-content: space-between; align-items: center; }
.alert-detail { margin: 6px 0; font-size: 13px; }
</style>
