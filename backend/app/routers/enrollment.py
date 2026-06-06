from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from typing import List, Optional
from datetime import datetime
from app.core.database import get_db
from app.dependencies import get_current_user, require_role
from app.core import events as ws_events
from app import models, schemas

router = APIRouter(prefix="/enrollments", tags=["选课"])


@router.post("/enroll/{course_id}")
def enroll(course_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "student":
        raise HTTPException(status_code=403, detail="仅学生可选课")

    max_retries = 3
    for attempt in range(max_retries):
        try:
            course = db.query(models.Course).filter(models.Course.id == course_id).with_for_update().first()
            if not course:
                raise HTTPException(status_code=404, detail="课程不存在")
            if course.status != "open":
                raise HTTPException(status_code=400, detail="课程不可选")

            existing = db.query(models.Enrollment).filter(
                models.Enrollment.student_id == current_user.id,
                models.Enrollment.course_id == course_id,
                models.Enrollment.status.in_(["enrolled", "completed"])
            ).first()
            if existing:
                raise HTTPException(status_code=400, detail="已选修该课程")

            my_enrollments = db.query(models.Enrollment).filter(
                models.Enrollment.student_id == current_user.id,
                models.Enrollment.status == "enrolled"
            ).all()
            for e in my_enrollments:
                c = db.query(models.Course).filter(models.Course.id == e.course_id).first()
                if c and c.schedule_day == course.schedule_day and c.schedule_time == course.schedule_time:
                    raise HTTPException(status_code=400, detail=f"与课程 {c.name} 时间冲突")

            if course.enrolled >= course.capacity:
                raise HTTPException(status_code=400, detail="课程已满")

            old_version = course.version
            enrollment = models.Enrollment(student_id=current_user.id, course_id=course_id)
            db.add(enrollment)

            update_result = db.query(models.Course).filter(
                models.Course.id == course_id,
                models.Course.version == old_version
            ).update(
                {
                    models.Course.enrolled: models.Course.enrolled + 1,
                    models.Course.version: old_version + 1
                },
                synchronize_session=False
            )

            if update_result == 0:
                db.rollback()
                continue

            refreshed_course = db.query(models.Course).filter(models.Course.id == course_id).first()
            if refreshed_course and refreshed_course.enrolled >= refreshed_course.capacity:
                refreshed_course.status = "full"

            if refreshed_course and refreshed_course.enrolled > refreshed_course.capacity:
                notification = models.Notification(
                    user_id=current_user.id,
                    title="选课超选提醒",
                    content=f"您选修的课程「{refreshed_course.name}」发生超选情况，管理员可能会进行人工调整，请留意后续通知。",
                    type="over_enroll",
                    related_course_id=course_id
                )
                db.add(notification)
                db.flush()
                ws_events.notify_notification_received(current_user.id, notification.id, "over_enroll")

            db.commit()
            final_course = db.query(models.Course).filter(models.Course.id == course_id).first()
            ws_events.notify_enrollment_changed(course_id, current_user.id, "enroll")
            if final_course:
                ws_events.notify_course_status_updated(
                    course_id, final_course.status, final_course.enrolled, final_course.capacity
                )
            return {"message": "选课成功"}

        except HTTPException:
            raise
        except Exception as e:
            db.rollback()
            if attempt == max_retries - 1:
                raise HTTPException(status_code=500, detail=f"选课失败，请稍后重试: {str(e)}")

    raise HTTPException(status_code=500, detail="选课并发冲突，请稍后重试")


@router.post("/drop/{course_id}")
def drop_course(course_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "student":
        raise HTTPException(status_code=403, detail="仅学生可退课")
    enrollment = db.query(models.Enrollment).filter(
        models.Enrollment.student_id == current_user.id,
        models.Enrollment.course_id == course_id,
        models.Enrollment.status == "enrolled"
    ).first()
    if not enrollment:
        raise HTTPException(status_code=404, detail="未选修该课程")
    enrollment.status = "dropped"
    enrollment.dropped_at = datetime.now()
    course = db.query(models.Course).filter(models.Course.id == course_id).with_for_update().first()
    if course:
        old_version = course.version
        new_enrolled = max(0, course.enrolled - 1)
        update_result = db.query(models.Course).filter(
            models.Course.id == course_id,
            models.Course.version == old_version
        ).update(
            {
                models.Course.enrolled: new_enrolled,
                models.Course.status: "open" if course.status == "full" else course.status,
                models.Course.version: old_version + 1
            },
            synchronize_session=False
        )
        if update_result == 0:
            db.rollback()
            raise HTTPException(status_code=500, detail="退课并发冲突，请稍后重试")
    db.commit()
    final_course = db.query(models.Course).filter(models.Course.id == course_id).first()
    ws_events.notify_enrollment_changed(course_id, current_user.id, "drop")
    if final_course:
        ws_events.notify_course_status_updated(
            course_id, final_course.status, final_course.enrolled, final_course.capacity
        )
    return {"message": "退课成功"}


@router.get("/my", response_model=List[schemas.MyCourseOut])
def my_courses(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    enrollments = db.query(models.Enrollment).filter(
        models.Enrollment.student_id == current_user.id,
        models.Enrollment.status.in_(["enrolled", "completed"])
    ).order_by(models.Enrollment.enrolled_at.desc()).all()
    result = []
    for e in enrollments:
        c = db.query(models.Course).filter(models.Course.id == e.course_id).first()
        if c:
            result.append(schemas.MyCourseOut(
                id=e.id,
                course_id=c.id,
                code=c.code,
                name=c.name,
                credit=c.credit,
                teacher_name=c.teacher.real_name if c.teacher else "",
                schedule_day=c.schedule_day or "",
                schedule_time=c.schedule_time or "",
                location=c.location or "",
                status=e.status,
                enrolled_at=e.enrolled_at
            ))
    return result


@router.get("/notifications", response_model=List[schemas.NotificationOut])
def get_notifications(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    unread_only: bool = False
):
    query = db.query(models.Notification).filter(models.Notification.user_id == current_user.id)
    if unread_only:
        query = query.filter(models.Notification.is_read == False)
    notifications = query.order_by(models.Notification.created_at.desc()).all()
    return notifications


@router.post("/notifications/read")
def mark_notifications_read(
    body: schemas.NotificationMarkRead,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    now = datetime.now()
    notifications = db.query(models.Notification).filter(
        models.Notification.id.in_(body.notification_ids),
        models.Notification.user_id == current_user.id
    ).all()
    for n in notifications:
        n.is_read = True
        n.read_at = now
    db.commit()
    return {"message": f"已标记 {len(notifications)} 条通知为已读"}


@router.get("/notifications/unread-count")
def get_unread_notification_count(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    count = db.query(func.count(models.Notification.id)).filter(
        models.Notification.user_id == current_user.id,
        models.Notification.is_read == False
    ).scalar()
    return {"unread_count": count}
