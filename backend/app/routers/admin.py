from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from app.core.database import get_db
from app.dependencies import require_role
from app.core import events as ws_events
from app import models, schemas
from datetime import datetime

router = APIRouter(prefix="/admin", tags=["管理"])


@router.get("/stats", response_model=schemas.StatsOut)
def get_stats(db: Session = Depends(get_db), _=Depends(require_role("admin"))):
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    students = db.query(models.User).filter(models.User.role == "student").count()
    teachers = db.query(models.User).filter(models.User.role == "teacher").count()
    courses = db.query(models.Course).count()
    enrollments = db.query(models.Enrollment).filter(models.Enrollment.status == "enrolled").count()
    today_enroll = db.query(models.Enrollment).filter(models.Enrollment.enrolled_at >= today).count()
    return {
        "student_count": students,
        "teacher_count": teachers,
        "course_count": courses,
        "enrollment_count": enrollments,
        "today_enrollments": today_enroll
    }


@router.get("/users")
def list_users(role: str = None, db: Session = Depends(get_db), _=Depends(require_role("admin"))):
    q = db.query(models.User)
    if role:
        q = q.filter(models.User.role == role)
    return q.order_by(models.User.id.desc()).all()


@router.get("/over-enroll-courses", response_model=List[schemas.OverEnrollCourseOut])
def list_over_enroll_courses(
    db: Session = Depends(get_db),
    _=Depends(require_role("admin"))
):
    over_enroll_courses = []
    courses = db.query(models.Course).all()
    for course in courses:
        actual_enrolled = db.query(func.count(models.Enrollment.id)).filter(
            models.Enrollment.course_id == course.id,
            models.Enrollment.status == "enrolled"
        ).scalar() or 0
        if actual_enrolled > course.capacity:
            overflow_count = actual_enrolled - course.capacity
            over_enrollments = db.query(models.Enrollment).filter(
                models.Enrollment.course_id == course.id,
                models.Enrollment.status == "enrolled"
            ).order_by(models.Enrollment.enrolled_at.desc()).limit(overflow_count).all()
            students_info = []
            for e in over_enrollments:
                student = db.query(models.User).filter(models.User.id == e.student_id).first()
                students_info.append(schemas.OverEnrollStudentOut(
                    enrollment_id=e.id,
                    student_id=e.student_id,
                    student_name=student.real_name if student else "",
                    student_no=student.student_id if student else None,
                    enrolled_at=e.enrolled_at
                ))
            over_enroll_courses.append(schemas.OverEnrollCourseOut(
                course_id=course.id,
                course_code=course.code,
                course_name=course.name,
                capacity=course.capacity,
                enrolled_count=actual_enrolled,
                overflow_count=overflow_count,
                over_enrolled_students=students_info
            ))
    return over_enroll_courses


@router.get("/course/{course_id}/enrollments", response_model=List[schemas.EnrollmentDetailOut])
def list_course_enrollments(
    course_id: int,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    _=Depends(require_role("admin"))
):
    course = db.query(models.Course).filter(models.Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="课程不存在")
    query = db.query(models.Enrollment).filter(models.Enrollment.course_id == course_id)
    if status:
        query = query.filter(models.Enrollment.status == status)
    enrollments = query.order_by(models.Enrollment.enrolled_at.desc()).all()
    result = []
    for e in enrollments:
        student = db.query(models.User).filter(models.User.id == e.student_id).first()
        result.append(schemas.EnrollmentDetailOut(
            id=e.id,
            student_id=e.student_id,
            student_name=student.real_name if student else "",
            student_no=student.student_id if student else "",
            course_id=course.id,
            course_name=course.name,
            status=e.status,
            enrolled_at=e.enrolled_at
        ))
    return result


@router.post("/force-drop/{enrollment_id}")
def force_drop_enrollment(
    enrollment_id: int,
    body: schemas.AdminDropEnrollIn,
    db: Session = Depends(get_db),
    _=Depends(require_role("admin"))
):
    if not body.reason or not body.reason.strip():
        raise HTTPException(status_code=400, detail="必须填写退选原因")
    if not body.compensation_plan or not body.compensation_plan.strip():
        raise HTTPException(status_code=400, detail="必须提供补偿方案")

    enrollment = db.query(models.Enrollment).filter(models.Enrollment.id == enrollment_id).first()
    if not enrollment:
        raise HTTPException(status_code=404, detail="选课记录不存在")
    if enrollment.status != "enrolled":
        raise HTTPException(status_code=400, detail="该选课记录当前状态不可退选")

    student = db.query(models.User).filter(models.User.id == enrollment.student_id).first()
    course_info = db.query(models.Course).filter(models.Course.id == enrollment.course_id).first()
    if not student or not course_info:
        raise HTTPException(status_code=404, detail="学生或课程信息不存在")

    enrollment.status = "dropped"
    enrollment.dropped_at = datetime.now()

    course = db.query(models.Course).filter(models.Course.id == enrollment.course_id).with_for_update().first()
    if course:
        old_version = course.version
        new_enrolled = max(0, course.enrolled - 1)
        new_status = "open" if course.status == "full" and new_enrolled < course.capacity else course.status
        update_result = db.query(models.Course).filter(
            models.Course.id == enrollment.course_id,
            models.Course.version == old_version
        ).update(
            {
                models.Course.enrolled: new_enrolled,
                models.Course.status: new_status,
                models.Course.version: old_version + 1
            },
            synchronize_session=False
        )
        if update_result == 0:
            db.rollback()
            raise HTTPException(status_code=500, detail="操作并发冲突，请稍后重试")

    over_enroll_notification = models.Notification(
        user_id=student.id,
        title="选课超选提醒",
        content=(
            f"检测到您选修的课程「{course_info.name}」出现超选情况，"
            f"实际选课人数({course_info.enrolled})超出课程容量({course_info.capacity})。"
        ),
        type="over_enroll",
        related_course_id=enrollment.course_id
    )
    db.add(over_enroll_notification)
    db.flush()

    admin_notification = models.Notification(
        user_id=student.id,
        title="选课调整及补偿通知",
        content=(
            f"由于课程超选，管理员已将您从课程「{course_info.name}」中移除。\n"
            f"处理原因：{body.reason.strip()}\n\n"
            f"补偿方案：{body.compensation_plan.strip()}\n\n"
            f"如有疑问，请联系教务处。"
        ),
        type="compensation",
        related_course_id=enrollment.course_id,
        compensation_plan=body.compensation_plan.strip()
    )
    db.add(admin_notification)
    db.flush()

    ws_events.notify_notification_received(student.id, over_enroll_notification.id, "over_enroll")
    ws_events.notify_notification_received(student.id, admin_notification.id, "compensation")

    db.commit()
    ws_events.notify_enrollment_changed(enrollment.course_id, enrollment.student_id, "force_drop")
    final_course = db.query(models.Course).filter(models.Course.id == enrollment.course_id).first()
    if final_course:
        ws_events.notify_course_status_updated(
            enrollment.course_id, final_course.status, final_course.enrolled, final_course.capacity
        )
    ws_events.notify_over_enroll_updated()
    return {
        "message": "强制退选成功，已发送超选提醒和补偿方案通知",
        "student_notified": True,
        "notifications_sent": 2
    }


@router.post("/notify-student/{student_id}")
def send_notification_to_student(
    student_id: int,
    title: str,
    content: str,
    related_course_id: Optional[int] = None,
    compensation_plan: Optional[str] = None,
    notification_type: str = "system",
    db: Session = Depends(get_db),
    _=Depends(require_role("admin"))
):
    student = db.query(models.User).filter(models.User.id == student_id, models.User.role == "student").first()
    if not student:
        raise HTTPException(status_code=404, detail="学生不存在")
    notification = models.Notification(
        user_id=student.id,
        title=title,
        content=content,
        type=notification_type,
        related_course_id=related_course_id,
        compensation_plan=compensation_plan
    )
    db.add(notification)
    db.commit()
    ws_events.notify_notification_received(student.id, notification.id, notification_type)
    return {"message": "通知发送成功", "notification_id": notification.id}


@router.get("/notifications/all")
def list_all_notifications(
    user_id: Optional[int] = None,
    notification_type: Optional[str] = None,
    is_read: Optional[bool] = None,
    db: Session = Depends(get_db),
    _=Depends(require_role("admin"))
):
    query = db.query(models.Notification)
    if user_id is not None:
        query = query.filter(models.Notification.user_id == user_id)
    if notification_type:
        query = query.filter(models.Notification.type == notification_type)
    if is_read is not None:
        query = query.filter(models.Notification.is_read == is_read)
    return query.order_by(models.Notification.created_at.desc()).all()
