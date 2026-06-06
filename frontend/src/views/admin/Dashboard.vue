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
        <span>检测到 <b>{{ overEnrollCourses.length }}</b> 门课程出现超选，共超选 <b>{{ totalOverflow }}</b> 人
      </div>
      <el-button type="danger" size="small" @click="$router.push('/admin/over-enroll')">立即处理</el-button>
      </template>
      <div class="alert-detail" v-for="c in overEnrollCourses" :key="c.course_id">
        · {{ c.course_name }}（{{ c.course_code }}）：超出 {{ c.overflow_count }} 人</div>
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
import { ref, computed, onMounted } from 'vue'
import request from '../../api/request'

const stats = ref({})
const overEnrollCourses = ref([])
const totalOverflow = computed(() => overEnrollCourses.value.reduce((s, c) => s + c.overflow_count, 0))

onMounted(async () => {
  stats.value = await request.get('/admin/stats')
  try {
    overEnrollCourses.value = await request.get('/admin/over-enroll-courses')
  } catch {}
})
</script>

<style scoped>
.stat-label { font-size: 14px; color: #666; margin-bottom: 10px; }
.stat-value { font-size: 28px; font-weight: bold; color: #667eea; }
.alert-title { display: flex; justify-content: space-between; align-items: center; }
.alert-detail { margin-top: 6px 0; font-size: 13px; }
</style>
