from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import decode_token
from app.core.websocket_manager import ws_manager, EventType, WSMessage
from app import models
import json
import asyncio
import logging

logger = logging.getLogger(__name__)
router = APIRouter(tags=["WebSocket"])


def _get_ws_user(
    db: Session,
    token: str
):
    if not token:
        return None
    token = token.replace("Bearer ", "").strip()
    payload = decode_token(token)
    if not payload or "sub" not in payload:
        return None
    user = db.query(models.User).filter(
        models.User.id == int(payload["sub"]),
        models.User.is_active == True
    ).first()
    return user


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(None),
    db: Session = Depends(get_db)
):
    user = _get_ws_user(db, token)
    if not user:
        await websocket.accept()
        err_msg = WSMessage("error", {"code": 401, "message": "未授权的连接"})
        await websocket.send_text(err_msg.to_json())
        await websocket.close(code=1008)
        return

    user_id = user.id
    role = user.role
    await ws_manager.connect(websocket, user_id, role)
    logger.info(f"WS connected: user={user_id} role={role}")

    ping_task = asyncio.create_task(_ping_loop(websocket))
    try:
        while True:
            try:
                data = await websocket.receive_text()
            except WebSocketDisconnect:
                break
            try:
                msg = json.loads(data)
                event = msg.get("event")
                payload = msg.get("data", {})
                if event == EventType.PING:
                    pong = WSMessage(EventType.PONG, {"client_time": payload.get("ts")})
                    await ws_manager._safe_send(websocket, pong)
                elif event == "subscribe":
                    channels = payload.get("channels", [])
                    ack = WSMessage("subscribed", {"channels": channels})
                    await ws_manager._safe_send(websocket, ack)
            except Exception as e:
                logger.warning(f"WS message parse error: {e}")
    finally:
        ping_task.cancel()
        await ws_manager.disconnect(websocket, user_id, role)
        logger.info(f"WS disconnected: user={user_id} role={role}")


async def _ping_loop(websocket: WebSocket, interval: int = 30):
    try:
        while True:
            await asyncio.sleep(interval)
            ping = WSMessage(EventType.PING, {})
            ok = await ws_manager._safe_send(websocket, ping)
            if not ok:
                break
    except asyncio.CancelledError:
        pass
    except Exception as e:
        logger.debug(f"WS ping loop ended: {e}")
