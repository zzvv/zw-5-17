from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict, List, Set, Callable, Optional
from datetime import datetime
import json
import asyncio
import logging

logger = logging.getLogger(__name__)


class WSMessage:
    def __init__(self, event: str, data: dict = None, timestamp: str = None):
        self.event = event
        self.data = data or {}
        self.timestamp = timestamp or datetime.now().isoformat()

    def to_dict(self):
        return {"event": self.event, "data": self.data, "timestamp": self.timestamp}

    def to_json(self):
        return json.dumps(self.to_dict(), ensure_ascii=False)


class EventType:
    ENROLLMENT_CHANGED = "enrollment_changed"
    OVER_ENROLL_UPDATED = "over_enroll_updated"
    NOTIFICATION_RECEIVED = "notification_received"
    COURSE_STATUS_UPDATED = "course_status_updated"
    STATS_UPDATED = "stats_updated"
    PING = "ping"
    PONG = "pong"
    WELCOME = "welcome"


class WebSocketManager:
    def __init__(self):
        self.active_connections: Dict[int, List[WebSocket]] = {}
        self.admin_connections: Set[WebSocket] = set()
        self.role_connections: Dict[str, Set[WebSocket]] = {
            "admin": set(),
            "teacher": set(),
            "student": set()
        }
        self._lock = asyncio.Lock()
        self._listeners: Dict[str, List[Callable]] = {}

    def on(self, event: str, callback: Callable):
        if event not in self._listeners:
            self._listeners[event] = []
        self._listeners[event].append(callback)

    def _emit(self, event: str, data: dict = None):
        for cb in self._listeners.get(event, []):
            try:
                cb(data)
            except Exception as e:
                logger.error(f"WS event listener error for {event}: {e}")

    async def connect(
        self,
        websocket: WebSocket,
        user_id: int,
        role: str
    ):
        await websocket.accept()
        async with self._lock:
            if user_id not in self.active_connections:
                self.active_connections[user_id] = []
            self.active_connections[user_id].append(websocket)
            if role in self.role_connections:
                self.role_connections[role].add(websocket)
            if role == "admin":
                self.admin_connections.add(websocket)

        welcome_msg = WSMessage(EventType.WELCOME, {
            "user_id": user_id,
            "role": role,
            "server_time": datetime.now().isoformat()
        })
        await self._safe_send(websocket, welcome_msg)
        self._emit("client_connected", {"user_id": user_id, "role": role})

    async def disconnect(self, websocket: WebSocket, user_id: int, role: str):
        async with self._lock:
            if user_id in self.active_connections:
                if websocket in self.active_connections[user_id]:
                    self.active_connections[user_id].remove(websocket)
                if not self.active_connections[user_id]:
                    del self.active_connections[user_id]
            if role in self.role_connections and websocket in self.role_connections[role]:
                self.role_connections[role].remove(websocket)
            if websocket in self.admin_connections:
                self.admin_connections.remove(websocket)
        self._emit("client_disconnected", {"user_id": user_id, "role": role})

    async def _safe_send(self, websocket: WebSocket, message: WSMessage):
        try:
            await websocket.send_text(message.to_json())
            return True
        except WebSocketDisconnect:
            return False
        except Exception as e:
            logger.warning(f"WS send error: {e}")
            return False

    async def _broadcast_to_set(self, connections: Set[WebSocket], message: WSMessage):
        dead = []
        for ws in connections:
            ok = await self._safe_send(ws, message)
            if not ok:
                dead.append(ws)
        if dead:
            async with self._lock:
                for d in dead:
                    for role_set in self.role_connections.values():
                        role_set.discard(d)
                    self.admin_connections.discard(d)
                    for uid, conns in list(self.active_connections.items()):
                        if d in conns:
                            conns.remove(d)
                            if not conns:
                                del self.active_connections[uid]

    async def send_to_user(self, user_id: int, event: str, data: dict = None):
        message = WSMessage(event, data)
        self._emit(event, data)
        conns = self.active_connections.get(user_id, [])
        dead = []
        for ws in conns:
            ok = await self._safe_send(ws, message)
            if not ok:
                dead.append(ws)
        if dead:
            async with self._lock:
                for d in dead:
                    if d in self.active_connections.get(user_id, []):
                        self.active_connections[user_id].remove(d)

    async def send_to_role(self, role: str, event: str, data: dict = None):
        message = WSMessage(event, data)
        self._emit(event, data)
        await self._broadcast_to_set(self.role_connections.get(role, set()), message)

    async def send_to_admins(self, event: str, data: dict = None):
        message = WSMessage(event, data)
        self._emit(event, data)
        await self._broadcast_to_set(self.admin_connections, message)

    async def broadcast(self, event: str, data: dict = None):
        message = WSMessage(event, data)
        self._emit(event, data)
        all_conns: Set[WebSocket] = set()
        for conns in self.active_connections.values():
            all_conns.update(conns)
        await self._broadcast_to_set(all_conns, message)

    def get_connected_count(self, role: Optional[str] = None) -> int:
        if role:
            return len(self.role_connections.get(role, set()))
        return sum(len(c) for c in self.active_connections.values())


ws_manager = WebSocketManager()
