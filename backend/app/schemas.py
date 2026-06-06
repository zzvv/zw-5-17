from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from decimal import Decimal

class UserBase(BaseModel):
    username: str
    real_name: Optional[str] = None
    student_id: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    role: str = "student"

class UserCreate(UserBase):
    password: str

class UserOut(UserBase):
    id: int
    is_active: bool
    created_at: datetime
    class Config:
        from_attributes = True

class LoginForm(BaseModel):
    username: str
    password: str

class TokenOut(BaseModel):
    token: str
    user: UserOut

class CourseBase(BaseModel):
    code: str
    name: str
    description: Optional[str] = None
    credit: Decimal = 2.0
    capacity: int = 50
    teacher_id: int
    schedule_day: Optional[str] = None
    schedule_time: Optional[str] = None
    location: Optional[str] = None
    status: str = "open"

class CourseOut(CourseBase):
    id: int
    enrolled: int
    teacher_name: Optional[str] = None
    created_at: datetime
    class Config:
        from_attributes = True

class EnrollmentOut(BaseModel):
    id: int
    student_id: int
    course_id: int
    status: str
    enrolled_at: datetime
    class Config:
        from_attributes = True

class MyCourseOut(BaseModel):
    id: int
    course_id: int
    code: str
    name: str
    credit: Decimal
    teacher_name: str
    schedule_day: str
    schedule_time: str
    location: str
    status: str
    enrolled_at: datetime

class GradeBase(BaseModel):
    regular_score: Optional[Decimal] = None
    midterm_score: Optional[Decimal] = None
    final_score: Optional[Decimal] = None

class GradeOut(GradeBase):
    id: int
    student_id: int
    course_id: int
    total_score: Optional[Decimal] = None
    gpa: Optional[Decimal] = None
    created_at: datetime
    class Config:
        from_attributes = True

class GradeInput(BaseModel):
    student_id: int
    course_id: int
    regular_score: Optional[Decimal] = None
    midterm_score: Optional[Decimal] = None
    final_score: Optional[Decimal] = None

class TranscriptItem(BaseModel):
    course_name: str
    credit: Decimal
    total_score: Decimal
    gpa: Decimal

class TranscriptOut(BaseModel):
    student_id: int
    student_name: str
    total_credits: Decimal
    gpa: Decimal
    courses: List[TranscriptItem]

class StatsOut(BaseModel):
    student_count: int
    teacher_count: int
    course_count: int
    enrollment_count: int
    today_enrollments: int

class NotificationOut(BaseModel):
    id: int
    user_id: int
    title: str
    content: str
    type: str
    is_read: bool
    related_course_id: Optional[int] = None
    compensation_plan: Optional[str] = None
    created_at: datetime
    read_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class NotificationMarkRead(BaseModel):
    notification_ids: List[int]

class OverEnrollStudentOut(BaseModel):
    enrollment_id: int
    student_id: int
    student_name: str
    student_no: Optional[str] = None
    enrolled_at: datetime

class OverEnrollCourseOut(BaseModel):
    course_id: int
    course_code: str
    course_name: str
    capacity: int
    enrolled_count: int
    overflow_count: int
    over_enrolled_students: List[OverEnrollStudentOut]

class AdminDropEnrollIn(BaseModel):
    reason: str
    compensation_plan: str

class EnrollmentDetailOut(BaseModel):
    id: int
    student_id: int
    student_name: str
    student_no: str
    course_id: int
    course_name: str
    status: str
    enrolled_at: datetime
    class Config:
        from_attributes = True
