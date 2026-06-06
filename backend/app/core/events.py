import asyncio
import threading
from typing import Optional
from app.core.websocket_manager import ws_manager, EventType
import logging

logger = logging.getLogger(__name__)

_event_loop: Optional[asyncio.AbstractEventLoop] = None
_loop_thread: Optional[threading.Thread] = None


def _ensure_loop():
    global _event_loop, _loop_thread
    if _event_loop and _event_loop.is_running():
        return _event_loop
    try:
        _event_loop = asyncio.get_event_loop()
        if _event_loop.is_running():
            return _event_loop
    except RuntimeError:
        pass
    if _event_loop is None or not _event_loop.is_running():
        _event_loop = asyncio.new_event_loop()
        def _run():
            asyncio.set_event_loop(_event_loop)
            _event_loop.run_forever()
        _loop_thread = threading.Thread(target=_run, daemon=True)
        _loop_thread.start()
    return _event_loop


def _run_async(coro):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.create_task(coro)
            return
    except RuntimeError:
        pass
    loop = _ensure_loop()
    asyncio.run_coroutine_threadsafe(coro, loop)


def notify_enrollment_changed(course_id: int, student_id: int, action: str):
    try:
        _run_async(ws_manager.send_to_role("admin", EventType.ENROLLMENT_CHANGED, {
            "course_id": course_id,
            "student_id": student_id,
            "action": action
        }))
        _run_async(ws_manager.send_to_admins(EventType.OVER_ENROLL_UPDATED, {}))
        _run_async(ws_manager.send_to_admins(EventType.STATS_UPDATED, {}))
    except Exception as e:
        logger.warning(f"notify_enrollment_changed error: {e}")


def notify_notification_received(user_id: int, notification_id: int, notification_type: str):
    try:
        _run_async(ws_manager.send_to_user(user_id, EventType.NOTIFICATION_RECEIVED, {
            "notification_id": notification_id,
            "type": notification_type
        }))
    except Exception as e:
        logger.warning(f"notify_notification_received error: {e}")


def notify_course_status_updated(course_id: int, status: str, enrolled: int, capacity: int):
    try:
        _run_async(ws_manager.broadcast(EventType.COURSE_STATUS_UPDATED, {
            "course_id": course_id,
            "status": status,
            "enrolled": enrolled,
            "capacity": capacity
        }))
        _run_async(ws_manager.send_to_admins(EventType.OVER_ENROLL_UPDATED, {}))
    except Exception as e:
        logger.warning(f"notify_course_status_updated error: {e}")


def notify_over_enroll_updated():
    try:
        _run_async(ws_manager.send_to_admins(EventType.OVER_ENROLL_UPDATED, {}))
        _run_async(ws_manager.send_to_admins(EventType.STATS_UPDATED, {}))
    except Exception as e:
        logger.warning(f"notify_over_enroll_updated error: {e}")
