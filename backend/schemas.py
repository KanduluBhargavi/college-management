# ════════════════════════════════════════════
#  schemas.py  —  Pydantic request/response models
# ════════════════════════════════════════════

from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional, List
from datetime import datetime, date, time
from enum import Enum


# ── Enums ──────────────────────────────────
class RoleEnum(str, Enum):
    student = "student"
    teacher = "teacher"
    admin   = "admin"

class StatusEnum(str, Enum):
    active   = "active"
    inactive = "inactive"


# ══════════════════════════════════
#  AUTH
# ══════════════════════════════════

class RegisterRequest(BaseModel):
    full_name : str        = Field(..., min_length=2, max_length=120)
    email     : EmailStr
    password  : str        = Field(..., min_length=8)
    role      : RoleEnum   = RoleEnum.student

class LoginRequest(BaseModel):
    email    : EmailStr
    password : str

class TokenResponse(BaseModel):
    access_token : str
    token_type   : str = "bearer"
    user         : "UserOut"

class UserOut(BaseModel):
    id        : int
    full_name : str
    email     : str
    role      : RoleEnum
    status    : StatusEnum
    created_at: datetime

    class Config:
        from_attributes = True


# ══════════════════════════════════
#  PROFILES
# ══════════════════════════════════

class StudentProfileOut(BaseModel):
    student_id : Optional[str]
    department : Optional[str]
    year       : Optional[int]
    semester   : Optional[str]
    advisor    : Optional[str]
    credits    : Optional[int]

    class Config:
        from_attributes = True

class TeacherProfileOut(BaseModel):
    employee_id  : Optional[str]
    department   : Optional[str]
    office       : Optional[str]
    office_hours : Optional[str]

    class Config:
        from_attributes = True

class StudentDashboardOut(BaseModel):
    user              : UserOut
    profile           : Optional[StudentProfileOut]
    attendance_pct    : float
    gpa               : float
    credits           : int
    classes_today     : int

class TeacherDashboardOut(BaseModel):
    user             : UserOut
    profile          : Optional[TeacherProfileOut]
    total_students   : int
    total_classes    : int
    pending_reviews  : int

class AdminDashboardOut(BaseModel):
    total_students   : int
    total_teachers   : int
    total_courses    : int
    avg_attendance   : float


# ══════════════════════════════════
#  COURSES
# ══════════════════════════════════

class CourseOut(BaseModel):
    id         : int
    code       : str
    name       : str
    department : Optional[str]
    credits    : int
    teacher_id : Optional[int]

    class Config:
        from_attributes = True


# ══════════════════════════════════
#  GRADES
# ══════════════════════════════════

class GradeCreate(BaseModel):
    student_id : int
    course_id  : int
    assignment : Optional[float] = Field(None, ge=0, le=100)
    midterm    : Optional[float] = Field(None, ge=0, le=100)
    final_exam : Optional[float] = Field(None, ge=0, le=100)

class GradeOut(BaseModel):
    id           : int
    student_id   : int
    student_name : str
    course_code  : str
    course_name  : str
    assignment   : Optional[float]
    midterm      : Optional[float]
    final_exam   : Optional[float]
    grade_letter : Optional[str]
    created_at   : datetime

    class Config:
        from_attributes = True

class GradeUpdate(BaseModel):
    assignment : Optional[float] = Field(None, ge=0, le=100)
    midterm    : Optional[float] = Field(None, ge=0, le=100)
    final_exam : Optional[float] = Field(None, ge=0, le=100)


# ══════════════════════════════════
#  ATTENDANCE
# ══════════════════════════════════

class AttendanceCreate(BaseModel):
    student_id : int
    course_id  : int
    date       : date
    present    : bool = True

class AttendanceBulkCreate(BaseModel):
    course_id  : int
    date       : date
    records    : List[dict]   # [{"student_id": 1, "present": true}, ...]

class AttendanceOut(BaseModel):
    id         : int
    student_id : int
    course_id  : int
    date       : date
    present    : bool

    class Config:
        from_attributes = True

class SubjectAttendance(BaseModel):
    course_code : str
    course_name : str
    total       : int
    present     : int
    percentage  : float


# ══════════════════════════════════
#  SCHEDULE
# ══════════════════════════════════

class ScheduleOut(BaseModel):
    id         : int
    course_id  : int
    course_code: str
    course_name: str
    day        : str
    start_time : time
    end_time   : time
    room       : Optional[str]

    class Config:
        from_attributes = True


# ══════════════════════════════════
#  USERS (Admin)
# ══════════════════════════════════

class UserListItem(BaseModel):
    id        : int
    full_name : str
    email     : str
    role      : RoleEnum
    status    : StatusEnum
    created_at: datetime

    class Config:
        from_attributes = True

class UserStatusUpdate(BaseModel):
    status: StatusEnum


# Forward reference resolution
TokenResponse.model_rebuild()