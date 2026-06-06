<template>
  <div>
    <div class="page-header">
      <h2>超选异常处理</h2>
      <el-button type="primary" @click="loadData" :loading="loading">
        <el-icon><Refresh /></el-icon>刷新
      </el-button>
    </div>

    <el-empty v-if="!loading && courses.length === 0" description="暂无超选异常课程" style="margin-top: 60px" />

    <div v-else class="course-list">
      <el-card v-for="course in courses" :key="course.course_id" class="course-card" shadow="hover">
        <template #header>
          <div class="card-header">
            <div class="course-title">
              <el-tag type="danger" effect="dark">超选 {{ course.overflow_count }} 人</el-tag>
              <span class="course-name">{{ course.course_name }}</span>
              <span class="course-code">({{ course.course_code }})</span>
            </div>
            <div class="course-stats">
              <span>容量：<b>{{ course.capacity }}</b></span>
              <span>已选：<b class="danger-text">{{ course.enrolled_count }}</b></span>
              <span>超出：<b class="danger-text">{{ course.overflow_count }}</b></span>
            </div>
          </div>
        </template>

        <h4 style="margin: 0 0 12px 0; color: #606266">超选学生名单（按选课时间倒序，优先处理后选入者）</h4>
        <el-table :data="course.over_enrolled_students" size="small" border>
          <el-table-column prop="enrollment_id" label="选课ID" width="90" />
          <el-table-column prop="student_no" label="学号" width="130" />
          <el-table-column prop="student_name" label="姓名" width="120" />
          <el-table-column prop="enrolled_at" label="选课时间" width="180">
            <template #default="scope">{{ formatTime(scope.row.enrolled_at) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="160" align="center">
            <template #default="scope">
              <el-button
                size="small"
                type="danger"
                @click="openDropDialog(course, scope.row)"
              >
                强制退选
              </el-button>
            </template>
          </el-table-column>
        </el-table>

        <div class="batch-actions">
          <el-button
            type="warning"
            :disabled="course.over_enrolled_students.length === 0"
            @click="openBatchDropDialog(course)"
          >
            <el-icon><MagicStick /></el-icon>
            一键按顺序清退全部超选学生（{{ course.overflow_count }}人）
          </el-button>
        </div>
      </el-card>
    </div>

    <el-dialog
      v-model="dropDialogVisible"
      :title="`强制退选 - ${currentStudent?.student_name}(${currentStudent?.student_no || '无学号'})`"
      width="560px"
      :close-on-click-modal="false"
    >
      <el-alert
        type="warning"
        :closable="false"
        show-icon
        style="margin-bottom: 16px"
      >
        <template #title>
          退选后将自动给该学生发送 <b>超选提醒</b> 和 <b>补偿方案</b> 两条通知
        </template>
      </el-alert>
      <el-form :model="dropForm" label-width="100px">
        <el-form-item label="课程">
          <span>{{ currentCourse?.course_name }} ({{ currentCourse?.course_code }})</span>
        </el-form-item>
        <el-form-item label="退选原因" required>
          <el-input
            v-model="dropForm.reason"
            type="textarea"
            :rows="2"
            placeholder="请输入退选原因，如：课程超选按时间倒序清退"
            maxlength="200"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="补偿方案" required>
          <el-input
            v-model="dropForm.compensation_plan"
            type="textarea"
            :rows="4"
            placeholder="请输入补偿方案，如：1. 优先安排同类型其他课程补选；2. 可申请调整至下学期；3. ..."
            maxlength="500"
            show-word-limit
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dropDialogVisible = false">取消</el-button>
        <el-button type="danger" :loading="dropping" @click="confirmDrop">确认强制退选</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="batchDialogVisible"
      :title="`批量清退超选学生 - ${currentCourse?.course_name}`"
      width="560px"
      :close-on-click-modal="false"
    >
      <el-alert
        type="warning"
        :closable="false"
        show-icon
        style="margin-bottom: 16px"
      >
        <template #title>
          将按选课时间倒序清退全部 {{ currentCourse?.overflow_count }} 名超选学生，每位学生都会收到 <b>超选提醒</b> 和 <b>补偿方案</b> 两条通知
        </template>
      </el-alert>
      <el-form :model="batchForm" label-width="100px">
        <el-form-item label="退选原因" required>
          <el-input
            v-model="batchForm.reason"
            type="textarea"
            :rows="2"
            placeholder="请输入统一退选原因"
            maxlength="200"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="补偿方案" required>
          <el-input
            v-model="batchForm.compensation_plan"
            type="textarea"
            :rows="4"
            placeholder="请输入统一补偿方案"
            maxlength="500"
            show-word-limit
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="batchDialogVisible = false">取消</el-button>
        <el-button type="danger" :loading="batchDropping" @click="confirmBatchDrop">
          确认批量清退（{{ currentCourse?.overflow_count }}人）
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import request from '../../api/request'
import wsService, { WS_EVENTS } from '../../api/ws'
import { ElMessage, ElMessageBox } from 'element-plus'

const courses = ref([])
const loading = ref(false)

const dropDialogVisible = ref(false)
const dropping = ref(false)
const currentCourse = ref(null)
const currentStudent = ref(null)
const dropForm = ref({ reason: '', compensation_plan: '' })

const batchDialogVisible = ref(false)
const batchDropping = ref(false)
const batchForm = ref({ reason: '', compensation_plan: '' })

const formatTime = (t) => t ? new Date(t).toLocaleString('zh-CN') : '-'

const loadData = async () => {
  loading.value = true
  try {
    courses.value = await request.get('/admin/over-enroll-courses')
  } finally {
    loading.value = false
  }
}

const openDropDialog = (course, student) => {
  currentCourse.value = course
  currentStudent.value = student
  dropForm.value = { reason: '课程超选按选课时间倒序清退', compensation_plan: '' }
  dropDialogVisible.value = true
}

const openBatchDropDialog = (course) => {
  currentCourse.value = course
  batchForm.value = { reason: '课程超选按选课时间倒序清退', compensation_plan: '' }
  batchDialogVisible.value = true
}

const confirmDrop = async () => {
  if (!dropForm.value.reason.trim()) {
    ElMessage.warning('请输入退选原因')
    return
  }
  if (!dropForm.value.compensation_plan.trim()) {
    ElMessage.warning('请输入补偿方案')
    return
  }
  try {
    await ElMessageBox.confirm(
      `确定要将 ${currentStudent.value.student_name} 从「${currentCourse.value.course_name}」中强制退选吗？\n退选后将自动发送超选提醒和补偿方案通知。`,
      '确认强制退选',
      { type: 'warning', confirmButtonText: '确认退选' }
    )
  } catch {
    return
  }
  dropping.value = true
  try {
    await request.post(`/admin/force-drop/${currentStudent.value.enrollment_id}`, dropForm.value)
    ElMessage.success('退选成功，已发送超选提醒和补偿方案通知')
    dropDialogVisible.value = false
    loadData()
  } finally {
    dropping.value = false
  }
}

const confirmBatchDrop = async () => {
  if (!batchForm.value.reason.trim()) {
    ElMessage.warning('请输入退选原因')
    return
  }
  if (!batchForm.value.compensation_plan.trim()) {
    ElMessage.warning('请输入补偿方案')
    return
  }
  const count = currentCourse.value.overflow_count
  try {
    await ElMessageBox.confirm(
      `确定要按顺序批量清退 ${count} 名超选学生吗？\n每位学生都会收到超选提醒和补偿方案通知。`,
      '确认批量清退',
      { type: 'warning', confirmButtonText: `确认清退${count}人` }
    )
  } catch {
    return
  }
  batchDropping.value = true
  let success = 0
  let failed = 0
  const students = [...currentCourse.value.over_enrolled_students]
  for (const stu of students) {
    try {
      await request.post(`/admin/force-drop/${stu.enrollment_id}`, batchForm.value)
      success++
    } catch {
      failed++
    }
  }
  batchDropping.value = false
  batchDialogVisible.value = false
  if (failed === 0) {
    ElMessage.success(`批量清退完成，成功 ${success} 人，已全部发送通知`)
  } else {
    ElMessage.warning(`批量清退完成，成功 ${success} 人，失败 ${failed} 人`)
  }
  loadData()
}

let offOverEnroll = null
let offEnrollmentChanged = null
let offConnected = null

onMounted(() => {
  loadData()
  offOverEnroll = wsService.on(WS_EVENTS.OVER_ENROLL_UPDATED, loadData)
  offEnrollmentChanged = wsService.on(WS_EVENTS.ENROLLMENT_CHANGED, loadData)
  offConnected = wsService.on('_connected', loadData)
})

onUnmounted(() => {
  if (offOverEnroll) offOverEnroll()
  if (offEnrollmentChanged) offEnrollmentChanged()
  if (offConnected) offConnected()
})
</script>

<style scoped>
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
.page-header h2 { margin: 0; }
.course-list { display: flex; flex-direction: column; gap: 20px; }
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.course-title { display: flex; align-items: center; gap: 10px; }
.course-name { font-size: 18px; font-weight: bold; color: #303133; }
.course-code { color: #909399; }
.course-stats { display: flex; gap: 20px; color: #606266; font-size: 14px; }
.danger-text { color: #f56c6c; }
.batch-actions { margin-top: 16px; }
</style>
