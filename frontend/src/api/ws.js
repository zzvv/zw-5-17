import { useUserStore } from '../stores/user'

const WS_EVENTS = {
  WELCOME: 'welcome',
  PING: 'ping',
  PONG: 'pong',
  ENROLLMENT_CHANGED: 'enrollment_changed',
  OVER_ENROLL_UPDATED: 'over_enroll_updated',
  NOTIFICATION_RECEIVED: 'notification_received',
  COURSE_STATUS_UPDATED: 'course_status_updated',
  STATS_UPDATED: 'stats_updated',
  ERROR: 'error'
}

class WebSocketService {
  constructor() {
    this.ws = null
    this.listeners = new Map()
    this.reconnectAttempts = 0
    this.maxReconnectAttempts = 10
    this.reconnectDelay = 1000
    this.shouldReconnect = true
    this.manualClose = false
    this.connecting = false
    this.heartbeatTimer = null
    this.lastActivity = Date.now()
    this.userId = null
    this.role = null
  }

  _getWsUrl() {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const host = window.location.host
    const userStore = useUserStore()
    const token = encodeURIComponent(userStore.token || '')
    return `${proto}//${host}/ws?token=${token}`
  }

  isConnected() {
    return this.ws && this.ws.readyState === WebSocket.OPEN
  }

  connect() {
    const userStore = useUserStore()
    if (!userStore.token) {
      console.warn('[WS] No token, skip connect')
      return
    }
    if (this.connecting || this.isConnected()) {
      return
    }

    this.manualClose = false
    this.connecting = true
    try {
      const url = this._getWsUrl()
      this.ws = new WebSocket(url)
      console.log('[WS] Connecting...')
    } catch (e) {
      console.error('[WS] Create failed', e)
      this.connecting = false
      this._scheduleReconnect()
      return
    }

    this.ws.onopen = () => {
      console.log('[WS] Connected')
      this.connecting = false
      this.reconnectAttempts = 0
      this.lastActivity = Date.now()
      this._startHeartbeat()
      this._emit('_connected', {})
    }

    this.ws.onmessage = (event) => {
      this.lastActivity = Date.now()
      try {
        const msg = JSON.parse(event.data)
        const { event: evt, data } = msg
        if (evt === WS_EVENTS.PING) {
          this._send({ event: WS_EVENTS.PONG, data: { ts: Date.now() } })
          return
        }
        if (evt === WS_EVENTS.WELCOME && data) {
          this.userId = data.user_id
          this.role = data.role
        }
        this._emit(evt, data)
      } catch (e) {
        console.warn('[WS] Parse message failed', e)
      }
    }

    this.ws.onerror = (err) => {
      console.error('[WS] Error', err)
      this._emit('_error', err)
    }

    this.ws.onclose = (evt) => {
      console.log(`[WS] Closed code=${evt.code} reason=${evt.reason}`)
      this.connecting = false
      this._stopHeartbeat()
      this._emit('_disconnected', { code: evt.code })
      if (!this.manualClose && this.shouldReconnect) {
        this._scheduleReconnect()
      }
    }
  }

  disconnect() {
    this.manualClose = true
    this.shouldReconnect = false
    this._stopHeartbeat()
    if (this.ws) {
      try {
        this.ws.close(1000, 'client close')
      } catch (e) {}
      this.ws = null
    }
    this.connecting = false
  }

  on(event, handler) {
    if (!this.listeners.has(event)) {
      this.listeners.set(event, new Set())
    }
    this.listeners.get(event).add(handler)
    return () => this.off(event, handler)
  }

  off(event, handler) {
    if (this.listeners.has(event)) {
      this.listeners.get(event).delete(handler)
    }
  }

  once(event, handler) {
    const wrapper = (data) => {
      this.off(event, wrapper)
      handler(data)
    }
    this.on(event, wrapper)
  }

  _emit(event, data) {
    if (this.listeners.has(event)) {
      for (const h of this.listeners.get(event)) {
        try {
          h(data)
        } catch (e) {
          console.error(`[WS] Handler error for ${event}`, e)
        }
      }
    }
  }

  _send(obj) {
    if (this.isConnected()) {
      try {
        this.ws.send(JSON.stringify(obj))
      } catch (e) {
        console.warn('[WS] Send failed', e)
      }
    }
  }

  _startHeartbeat() {
    this._stopHeartbeat()
    this.heartbeatTimer = setInterval(() => {
      const idle = Date.now() - this.lastActivity
      if (idle > 60000) {
        console.warn('[WS] Idle too long, reconnect')
        this._forceReconnect()
        return
      }
      this._send({ event: WS_EVENTS.PING, data: { ts: Date.now() } })
    }, 25000)
  }

  _stopHeartbeat() {
    if (this.heartbeatTimer) {
      clearInterval(this.heartbeatTimer)
      this.heartbeatTimer = null
    }
  }

  _scheduleReconnect() {
    if (this.manualClose || !this.shouldReconnect) return
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.error('[WS] Max reconnect attempts reached')
      return
    }
    this.reconnectAttempts++
    const delay = Math.min(
      this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1),
      30000
    )
    console.log(`[WS] Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts})`)
    setTimeout(() => {
      if (!this.manualClose && this.shouldReconnect) {
        this.connect()
      }
    }, delay)
  }

  _forceReconnect() {
    try {
      if (this.ws) {
        this.ws.close()
      }
    } catch (e) {}
    this.ws = null
    this.connecting = false
    this._scheduleReconnect()
  }

  reset() {
    this.disconnect()
    this.listeners.clear()
    this.reconnectAttempts = 0
    this.shouldReconnect = true
    this.userId = null
    this.role = null
  }
}

const wsService = new WebSocketService()

export { wsService, WS_EVENTS }
export default wsService
