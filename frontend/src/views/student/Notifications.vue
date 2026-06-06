<template>
  <div>
    <div class="page-header">
      <h2>消息通知</h2>
      <div class="header-actions">
        <el-radio-group v-model="filterType" size="default" @change="loadData">
          <el-radio-button value="">全部</el-radio-button>
          <el-radio-button value="unread">未读</el-radio-button>
          <el-radio-button value="over_enroll">超选提醒</el-radio-button>
          <el-radio-button value="compensation">补偿方案</el-radio-button>
        </el-radio-group>
        <el-button
          type="primary"
          :disabled="unreadIds.length === 0"
          @click="markSelectedRead"
        >
          标记已读（{{ unreadIds.length }}）
        </el-button>
        <el-button :disabled="unreadIds.length === 0" @click="markAllRead">全部已读</el-button>
      </div>
    </div>

    <el-empty v-if="!loading && notifications.length === 0" description="暂无通知" style="margin-top: 60px" />

    <div v-else class="notification-list">
      <div
        v-for="n in notifications"
        :key="n.id"
        class="notification-item"
        :class="{ unread: !n.is_read, 'danger': n.type === 'over_enroll', 'warning': n.type === 'compensation' }"
      >
        <div class="item-left">
          <el-tag v-if="!n.is_read" type="danger" effect="dark" size="small" class="unread-tag">未读</el-tag>
          <el-tag v-if="n.type === 'over_enroll'" type="danger" size="small">超选提醒</el-tag>
          <el-tag v-else-if="n.type === 'compensation'" type="warning" size="small">补偿方案</el-tag>
          <el-tag v-else-if="n.type === 'admin'" type="primary" size="small">管理员</el-tag>
          <el-tag v-else type="info" size="small">系统</el-tag>
        </div>
        <div class="item-main">
          <div class="item-title">
            <b>{{ n.title }}</b>
            <span class="item-time">{{ formatTime(n.created_at) }}</span>
          </div>
          <div class="item-content">{{ n.content }}</div>
          <div v-if="n.compensation_plan" class="compensation-box">
            <div class="compensation-label">
              <el-icon><Present /></el-icon>补偿方案
            </div>
            <div class="compensation-text">{{ n.compensation_plan }}</div>
          </div>
        </div>
        <div class="item-right">
          <el-checkbox
            v-if="!n.is_read"
            :model-value="selectedIds.includes(n.id)"
            @change="toggleSelect(n.id)"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import request from '../../api/request'
import wsService, { WS_EVENTS } from '../../api/ws'
import { ElMessage } from 'element-plus'

const notifications = ref([])
const loading = ref(false)
const filterType = ref('')
const selectedIds = ref([])

const unreadIds = computed(() => notifications.value.filter(n => !n.is_read).map(n => n.id))

const formatTime = (t) => t ? new Date(t).toLocaleString('zh-CN') : '-'

const loadData = async () => {
  loading.value = true
  try {
    let data
    if (filterType.value === 'unread') {
      data = await request.get('/enrollments/notifications?unread_only=true')
    } else {
      data = await request.get('/enrollments/notifications')
    }
    if (filterType.value && filterType.value !== 'unread') {
      notifications.value = data.filter(n => n.type === filterType.value)
    } else {
      notifications.value = data
    }
    selectedIds.value = []
  } finally {
    loading.value = false
  }
}

const toggleSelect = (id) => {
  const idx = selectedIds.value.indexOf(id)
  if (idx > -1) {
    selectedIds.value.splice(idx, 1)
  } else {
    selectedIds.value.push(id)
  }
}

const markSelectedRead = async () => {
  if (selectedIds.value.length === 0) return
  await request.post('/enrollments/notifications/read', { notification_ids: selectedIds.value })
  ElMessage.success(`已标记 ${selectedIds.value.length} 条为已读`)
  selectedIds.value = []
  loadData()
}

const markAllRead = async () => {
  if (unreadIds.value.length === 0) return
  await request.post('/enrollments/notifications/read', { notification_ids: unreadIds.value })
  ElMessage.success('已全部标记为已读')
  loadData()
}

let offNotification = null
let offConnected = null

onMounted(() => {
  loadData()
  offNotification = wsService.on(WS_EVENTS.NOTIFICATION_RECEIVED, () => {
    loadData()
  })
  offConnected = wsService.on('_connected', loadData)
})

onUnmounted(() => {
  if (offNotification) offNotification()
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
.header-actions { display: flex; gap: 10px; align-items: center; }

.notification-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.notification-item {
  display: flex;
  gap: 14px;
  padding: 16px 18px;
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  transition: all 0.2s;
}
.notification-item.unread {
  background: #fef0f0;
  border-color: #fbc4c4;
}
.notification-item.danger {
  border-left: 4px solid #f56c6c;
}
.notification-item.warning {
  border-left: 4px solid #e6a23c;
}
.item-left {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 80px;
}
.unread-tag { width: fit-content; }
.item-main { flex: 1; }
.item-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}
.item-title b { font-size: 15px; color: #303133; }
.item-time { font-size: 12px; color: #909399; }
.item-content {
  white-space: pre-line;
  color: #606266;
  line-height: 1.6;
  font-size: 14px;
}
.compensation-box {
  margin-top: 12px;
  padding: 12px 14px;
  background: #fdf6ec;
  border: 1px solid #faecd8;
  border-radius: 6px;
}
.compensation-label {
  font-size: 13px;
  color: #e6a23c;
  font-weight: bold;
  margin-bottom: 6px;
  display: flex;
  align-items: center;
  gap: 4px;
}
.compensation-text {
  color: #606266;
  white-space: pre-line;
  line-height: 1.6;
  font-size: 13px;
}
.item-right { min-width: 40px; display: flex; align-items: center; justify-content: center; }
</style>
