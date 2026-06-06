<template>
  <router-view />
</template>

<script setup>
import { onMounted, onUnmounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useUserStore } from './stores/user'
import wsService, { WS_EVENTS } from './api/ws'
import { ElNotification } from 'element-plus'

const userStore = useUserStore()
const route = useRoute()

let offNotification = null
let offConnected = null

const handleNotificationReceived = (data) => {
  const typeText = {
    over_enroll: '超选提醒',
    compensation: '补偿方案',
    admin: '管理员通知',
    system: '系统通知'
  }[data.type] || '通知'
  ElNotification({
    title: `收到新${typeText}`,
    message: '请前往消息中心查看详情',
    type: data.type === 'over_enroll' ? 'error' : data.type === 'compensation' ? 'warning' : 'info',
    duration: 5000
  })
}

const ensureConnected = () => {
  if (userStore.token) {
    wsService.shouldReconnect = true
    wsService.connect()
  } else {
    wsService.reset()
  }
}

onMounted(() => {
  ensureConnected()
  offNotification = wsService.on(WS_EVENTS.NOTIFICATION_RECEIVED, handleNotificationReceived)
})

watch(
  () => userStore.token,
  () => {
    ensureConnected()
  },
  { immediate: true }
)

watch(
  () => route.fullPath,
  () => {
    if (userStore.token && !wsService.isConnected()) {
      wsService.connect()
    }
  }
)

onUnmounted(() => {
  if (offNotification) offNotification()
  if (offConnected) offConnected()
  wsService.disconnect()
})
</script>

<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
  font-family: 'Helvetica Neue', Helvetica, 'PingFang SC', 'Hiragino Sans GB',
    'Microsoft YaHei', Arial, sans-serif;
  background: #f5f7fa;
}
</style>
