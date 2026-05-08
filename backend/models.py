from sqlalchemy import Column, Integer, String, Float, Boolean, ForeignKey, DateTime, Enum, Date, Time
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from database import Base

class DayEnum(str, enum.Enum):
    Mon = "Mon"
    Tue = "Tue"
    Wed = "Wed"
    Thu = "Thu"
    Fri = "Fri"
    Sat = "Sat"
    Sun = "Sun"

class User(Base):
    __tablename__ = "users"

    id         = Column(Integer, primary_key=True, index=True)
    full_name  = Column(String)
    email      = Column(String, unique=True, index=True)
    password   = Column(String)
    role       = Column(String, default="student")
    status     = Column(String, default="active")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    student_profile    = relationship("StudentProfile", back_populates="user", uselist=False)
    teacher_profile    = relationship("TeacherProfile", back_populates="user", uselist=False)
    courses            = relationship("Course", back_populates="teacher", foreign_keys="Course.teacher_id")
    enrollments        = relationship("Enrollment", back_populates="student", foreign_keys="Enrollment.student_id")
    grades_received    = relationship("Grade", foreign_keys="Grade.student_id", back_populates="student")
    grades_given       = relationship("Grade", foreign_keys="Grade.teacher_id", back_populates="teacher")
    attendance_records = relationship("Attendance", foreign_keys="Attendance.student_id", back_populates="student")
    todos = relationship("Todo", foreign_keys="Todo.user_id", back_populates="user", cascade="all, delete")

class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id"))
    student_id = Column(String)
    department = Column(String)
    year       = Column(Integer)
    semester   = Column(String)
    advisor    = Column(String)
    credits    = Column(Integer)

    user = relationship("User", back_populates="student_profile")

class TeacherProfile(Base):
    __tablename__ = "teacher_profiles"

    id           = Column(Integer, primary_key=True, index=True)
    user_id      = Column(Integer, ForeignKey("users.id"))
    employee_id  = Column(String)
    department   = Column(String)
    office       = Column(String)
    office_hours = Column(String)

    user = relationship("User", back_populates="teacher_profile")

class Course(Base):
    __tablename__ = "courses"

    id         = Column(Integer, primary_key=True, index=True)
    code       = Column(String)
    name       = Column(String)
    department = Column(String)
    credits    = Column(Integer)
    teacher_id = Column(Integer, ForeignKey("users.id"))

    teacher            = relationship("User", back_populates="courses", foreign_keys=[teacher_id])
    enrollments        = relationship("Enrollment", back_populates="course")
    grades             = relationship("Grade", back_populates="course", cascade="all, delete")
    attendance_records = relationship("Attendance", back_populates="course", cascade="all, delete")
    schedules          = relationship("Schedule", back_populates="course", cascade="all, delete")

class Enrollment(Base):
    __tablename__ = "enrollments"

    id         = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id"))
    course_id  = Column(Integer, ForeignKey("courses.id"))

    student = relationship("User", back_populates="enrollments", foreign_keys=[student_id])
    course  = relationship("Course", back_populates="enrollments")

class Grade(Base):
    __tablename__ = "grades"

    id           = Column(Integer, primary_key=True, index=True)
    student_id   = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    course_id    = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"))
    teacher_id   = Column(Integer, ForeignKey("users.id"), nullable=True)
    assignment   = Column(Float, nullable=True)
    midterm      = Column(Float, nullable=True)
    final_exam   = Column(Float, nullable=True)
    grade_letter = Column(String(3), nullable=True)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())
    updated_at   = Column(DateTime(timezone=True), onupdate=func.now())

    student = relationship("User", foreign_keys=[student_id], back_populates="grades_received")
    teacher = relationship("User", foreign_keys=[teacher_id], back_populates="grades_given")
    course  = relationship("Course", back_populates="grades")

class Attendance(Base):
    __tablename__ = "attendance"

    id         = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    course_id  = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"))
    date       = Column(Date, nullable=False)
    present    = Column(Boolean, default=True)
    marked_by  = Column(Integer, ForeignKey("users.id"), nullable=True)

    student = relationship("User", foreign_keys=[student_id], back_populates="attendance_records")
    course  = relationship("Course", back_populates="attendance_records")

class Schedule(Base):
    __tablename__ = "schedules"

    id         = Column(Integer, primary_key=True, index=True)
    course_id  = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"))
    day        = Column(Enum(DayEnum), nullable=False)
    start_time = Column(Time, nullable=False)
    end_time   = Column(Time, nullable=False)
    room       = Column(String(100))

    course = relationship("Course", back_populates="schedules")

# ── Todo ───────────────────────────────────
class Todo(Base):
    __tablename__ = "todos"

    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    assigned_to = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    assigned_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_assigned = Column(Boolean, default=False)
    title       = Column(String(200), nullable=False)
    description = Column(String(500), nullable=True)
    deadline    = Column(DateTime(timezone=True), nullable=True)
    completed   = Column(Boolean, default=False)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    user        = relationship("User", foreign_keys=[user_id], back_populates="todos")
    assignee    = relationship("User", foreign_keys=[assigned_to])
    assigner    = relationship("User", foreign_keys=[assigned_by])