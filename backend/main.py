# ════════════════════════════════════════════
#  main.py  —  EduNexus FastAPI Application
# ════════════════════════════════════════════
#
#  ▸ Install dependencies:
#    pip install fastapi uvicorn sqlalchemy psycopg2-binary
#                passlib[bcrypt] python-jose[cryptography] python-multipart
#
#  ▸ Run:
#    uvicorn main:app --reload --host 0.0.0.0 --port 8000
#
#  ▸ API Docs: http://127.0.0.1:8000/docs

from fastapi import FastAPI, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func, case, and_
from datetime import date, datetime, timedelta
from typing import List, Optional
import math

import models
import schemas
from database import engine, get_db
from auth import (
    hash_password, verify_password, create_access_token,
    get_current_user, require_role
)

# ── Create all tables ──────────────────────
models.Base.metadata.create_all(bind=engine)

# ── App ────────────────────────────────────
app = FastAPI(
    title="EduNexus API",
    description="College Management System — Backend API",
    version="1.0.0"
)

# ── CORS — allow your frontend ─────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ══════════════════════════════════════════════
#  UTILITY
# ══════════════════════════════════════════════

def calc_grade_letter(avg: float) -> str:
    if avg >= 90: return "A"
    if avg >= 85: return "A-"
    if avg >= 80: return "B+"
    if avg >= 75: return "B"
    if avg >= 70: return "B-"
    if avg >= 65: return "C+"
    if avg >= 60: return "C"
    if avg >= 55: return "D"
    return "F"

def calc_weighted_avg(assignment, midterm, final_exam) -> Optional[float]:
    scores = [s for s in [assignment, midterm, final_exam] if s is not None]
    if not scores:
        return None
    weights = {3: [0.3, 0.3, 0.4], 2: [0.4, 0.6], 1: [1.0]}
    w = weights.get(len(scores), [1.0 / len(scores)] * len(scores))
    return round(sum(s * wi for s, wi in zip(scores, w)), 2)

def grade_to_gpa(letter: str) -> float:
    mapping = {"A": 4.0, "A-": 3.7, "B+": 3.3, "B": 3.0, "B-": 2.7,
               "C+": 2.3, "C": 2.0, "D": 1.0, "F": 0.0}
    return mapping.get(letter, 0.0)

def get_ordinal(n: int) -> str:
    return {1: "1st", 2: "2nd", 3: "3rd"}.get(n, f"{n}th")


# ══════════════════════════════════════════════
#  AUTH ROUTES
# ══════════════════════════════════════════════

@app.post("/register", response_model=schemas.TokenResponse, status_code=201,
          tags=["Auth"])
def register(payload: schemas.RegisterRequest, db: Session = Depends(get_db)):
    """Register a new user (student / teacher / admin)."""
    if db.query(models.User).filter(models.User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="Email already registered.")

    user = models.User(
        full_name=payload.full_name,
        email=payload.email,
        password=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.flush()  # get user.id before commit

    # Auto-create a profile
    if payload.role == "student":
        count = db.query(func.count(models.StudentProfile.id)).scalar() + 1
        profile = models.StudentProfile(
            user_id=user.id,
            student_id=f"STU-{datetime.now().year}-{count:04d}",
        )
        db.add(profile)
    elif payload.role == "teacher":
        count = db.query(func.count(models.TeacherProfile.id)).scalar() + 1
        profile = models.TeacherProfile(
            user_id=user.id,
            employee_id=f"TCH-{datetime.now().year}-{count:04d}",
        )
        db.add(profile)

    db.commit()
    db.refresh(user)

    token = create_access_token({"sub": str(user.id), "role": user.role})
    return {"access_token": token, "token_type": "bearer", "user": user}


@app.post("/login", response_model=schemas.TokenResponse, tags=["Auth"])
def login(payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    """Login and receive a JWT token."""
    user = db.query(models.User).filter(models.User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if user.status == "inactive":
        raise HTTPException(status_code=403, detail="Account is inactive.")

    token = create_access_token({"sub": str(user.id), "role": user.role})
    return {"access_token": token, "token_type": "bearer", "user": user}


@app.get("/me", response_model=schemas.UserOut, tags=["Auth"])
def get_me(current_user: models.User = Depends(get_current_user)):
    """Get the currently authenticated user."""
    return current_user


# ══════════════════════════════════════════════
#  STUDENT ROUTES
# ══════════════════════════════════════════════

@app.get("/student/dashboard", tags=["Student"])
def student_dashboard(
    current_user: models.User = Depends(require_role("student")),
    db: Session = Depends(get_db)
):
    """Returns all stats needed for the student dashboard overview."""
    profile = db.query(models.StudentProfile).filter(
        models.StudentProfile.user_id == current_user.id
    ).first()

    # ── Attendance % ──────────────────────
    att_rows = db.query(models.Attendance).filter(
        models.Attendance.student_id == current_user.id
    ).all()
    att_pct = round(sum(1 for r in att_rows if r.present) / len(att_rows) * 100, 1) if att_rows else 0.0

    # ── GPA ───────────────────────────────
    grade_rows = db.query(models.Grade).filter(
        models.Grade.student_id == current_user.id,
        models.Grade.grade_letter.isnot(None)
    ).all()
    gpa = round(sum(grade_to_gpa(g.grade_letter) for g in grade_rows) / len(grade_rows), 2) if grade_rows else 0.0

    # ── Credits ───────────────────────────
    credits = profile.credits if profile else 0

    # ── Classes today ─────────────────────
    today_day = date.today().strftime("%a")  # Mon, Tue …
    enrolled_course_ids = [e.course_id for e in db.query(models.Enrollment).filter(
        models.Enrollment.student_id == current_user.id
    ).all()]
    classes_today = db.query(models.Schedule).filter(
        models.Schedule.course_id.in_(enrolled_course_ids),
        models.Schedule.day == today_day
    ).count()

    return {
        "user": current_user,
        "profile": profile,
        "attendance_pct": att_pct,
        "gpa": gpa,
        "credits": credits,
        "classes_today": classes_today,
    }


@app.get("/student/attendance", response_model=List[schemas.SubjectAttendance], tags=["Student"])
def student_attendance(
    current_user: models.User = Depends(require_role("student")),
    db: Session = Depends(get_db)
):
    """Per-subject attendance percentages for the logged-in student."""
    enrollments = db.query(models.Enrollment).filter(
        models.Enrollment.student_id == current_user.id
    ).all()

    result = []
    for enr in enrollments:
        course = db.query(models.Course).get(enr.course_id)
        records = db.query(models.Attendance).filter(
            models.Attendance.student_id == current_user.id,
            models.Attendance.course_id  == enr.course_id
        ).all()
        total   = len(records)
        present = sum(1 for r in records if r.present)
        pct     = round(present / total * 100, 1) if total else 0.0

        result.append({
            "course_code": course.code,
            "course_name": course.name,
            "total":       total,
            "present":     present,
            "percentage":  pct,
        })
    return result


@app.get("/student/attendance/calendar", tags=["Student"])
def student_attendance_calendar(
    course_id: Optional[int] = None,
    current_user: models.User = Depends(require_role("student")),
    db: Session = Depends(get_db)
):
    """Returns daily attendance records for calendar view."""
    query = db.query(models.Attendance).filter(
        models.Attendance.student_id == current_user.id
    )
    if course_id:
        query = query.filter(models.Attendance.course_id == course_id)
    records = query.all()
    return [{"date": str(r.date), "present": r.present, "course_id": r.course_id} for r in records]


@app.get("/student/grades", tags=["Student"])
def student_grades(
    current_user: models.User = Depends(require_role("student")),
    db: Session = Depends(get_db)
):
    """All grades for the logged-in student."""
    rows = db.query(models.Grade, models.Course).join(
        models.Course, models.Grade.course_id == models.Course.id
    ).filter(models.Grade.student_id == current_user.id).all()

    result = []
    for grade, course in rows:
        avg = calc_weighted_avg(grade.assignment, grade.midterm, grade.final_exam)
        result.append({
            "id":           grade.id,
            "course_code":  course.code,
            "course_name":  course.name,
            "assignment":   grade.assignment,
            "midterm":      grade.midterm,
            "final_exam":   grade.final_exam,
            "average":      avg,
            "grade_letter": grade.grade_letter or (calc_grade_letter(avg) if avg else None),
            "pass":         (avg or 0) >= 60,
            "updated_at":   str(grade.updated_at or grade.created_at),
        })
    return result


@app.get("/student/schedule", tags=["Student"])
def student_schedule(
    current_user: models.User = Depends(require_role("student")),
    db: Session = Depends(get_db)
):
    """Weekly schedule for the logged-in student."""
    enrolled_ids = [e.course_id for e in db.query(models.Enrollment).filter(
        models.Enrollment.student_id == current_user.id
    ).all()]

    rows = db.query(models.Schedule, models.Course).join(
        models.Course, models.Schedule.course_id == models.Course.id
    ).filter(models.Schedule.course_id.in_(enrolled_ids)).all()

    schedule = {}
    colors = ["#4f8cff", "#7c5cfc", "#00e5c0", "#ffc84a", "#ff5c6c", "#4ade80"]
    color_map = {}
    color_idx = 0

    for sched, course in rows:
        day = sched.day
        if day not in schedule:
            schedule[day] = []
        if course.id not in color_map:
            color_map[course.id] = colors[color_idx % len(colors)]
            color_idx += 1
        schedule[day].append({
            "time":    f"{sched.start_time.strftime('%I:%M %p')} – {sched.end_time.strftime('%I:%M %p')}",
            "subject": f"{course.code} — {course.name}",
            "room":    sched.room or "TBD",
            "color":   color_map[course.id],
        })

    # Sort each day's classes by start time
    for day in schedule:
        schedule[day].sort(key=lambda x: x["time"])

    return schedule


# ══════════════════════════════════════════════
#  TEACHER ROUTES
# ══════════════════════════════════════════════

@app.get("/teacher/dashboard", tags=["Teacher"])
def teacher_dashboard(
    current_user: models.User = Depends(require_role("teacher")),
    db: Session = Depends(get_db)
):
    profile = db.query(models.TeacherProfile).filter(
        models.TeacherProfile.user_id == current_user.id
    ).first()

    my_courses = db.query(models.Course).filter(
        models.Course.teacher_id == current_user.id
    ).all()
    course_ids = [c.id for c in my_courses]

    total_students = db.query(func.count(models.Enrollment.id)).filter(
        models.Enrollment.course_id.in_(course_ids)
    ).scalar()

    pending_reviews = db.query(func.count(models.Grade.id)).filter(
        models.Grade.teacher_id == current_user.id,
        models.Grade.grade_letter.is_(None)
    ).scalar()

    return {
        "user":            current_user,
        "profile":         profile,
        "total_students":  total_students,
        "total_classes":   len(my_courses),
        "pending_reviews": pending_reviews,
    }


@app.get("/teacher/students", tags=["Teacher"])
def teacher_students(
    course_id: Optional[int] = None,
    search: Optional[str]     = None,
    current_user: models.User = Depends(require_role("teacher")),
    db: Session = Depends(get_db)
):
    """All students enrolled in this teacher's courses."""
    my_course_ids = [c.id for c in db.query(models.Course).filter(
        models.Course.teacher_id == current_user.id
    ).all()]

    if course_id:
        if course_id not in my_course_ids:
            raise HTTPException(403, "Not your course")
        filter_ids = [course_id]
    else:
        filter_ids = my_course_ids

    enrollments = db.query(models.Enrollment).filter(
        models.Enrollment.course_id.in_(filter_ids)
    ).all()

    result = []
    seen = set()
    for enr in enrollments:
        student = db.query(models.User).get(enr.student_id)
        if not student or student.id in seen:
            continue
        if search and search.lower() not in student.full_name.lower():
            continue
        seen.add(student.id)

        course = db.query(models.Course).get(enr.course_id)

        # Attendance %
        att = db.query(models.Attendance).filter(
            models.Attendance.student_id == student.id,
            models.Attendance.course_id == enr.course_id
        ).all()
        att_pct = round(sum(1 for a in att if a.present) / len(att) * 100, 1) if att else 0.0

        # Latest grade
        grade = db.query(models.Grade).filter(
            models.Grade.student_id == student.id,
            models.Grade.course_id == enr.course_id
        ).order_by(models.Grade.updated_at.desc()).first()
        grade_letter = grade.grade_letter if grade else "N/A"

        result.append({
            "id":         student.id,
            "name":       student.full_name,
            "email":      student.email,
            "class":      course.code,
            "attendance": att_pct,
            "grade":      grade_letter,
            "status":     student.status,
        })

    return result


@app.get("/teacher/courses", tags=["Teacher"])
def teacher_courses(
    current_user: models.User = Depends(require_role("teacher")),
    db: Session = Depends(get_db)
):
    return db.query(models.Course).filter(models.Course.teacher_id == current_user.id).all()


@app.post("/grades", tags=["Teacher", "Grades"])
def submit_grade(
    payload: schemas.GradeCreate,
    current_user: models.User = Depends(require_role("teacher", "admin")),
    db: Session = Depends(get_db)
):
    """Create or update a grade entry."""
    existing = db.query(models.Grade).filter(
        models.Grade.student_id == payload.student_id,
        models.Grade.course_id  == payload.course_id
    ).first()

    avg = calc_weighted_avg(payload.assignment, payload.midterm, payload.final_exam)
    letter = calc_grade_letter(avg) if avg is not None else None

    if existing:
        for field in ["assignment", "midterm", "final_exam"]:
            val = getattr(payload, field)
            if val is not None:
                setattr(existing, field, val)
        existing.grade_letter = letter
        existing.teacher_id   = current_user.id
        db.commit()
        db.refresh(existing)
        return existing
    else:
        grade = models.Grade(
            student_id   = payload.student_id,
            course_id    = payload.course_id,
            teacher_id   = current_user.id,
            assignment   = payload.assignment,
            midterm      = payload.midterm,
            final_exam   = payload.final_exam,
            grade_letter = letter,
        )
        db.add(grade)
        db.commit()
        db.refresh(grade)
        return grade


@app.get("/grades/recent", tags=["Teacher", "Grades"])
def recent_grades(
    limit: int = 10,
    current_user: models.User = Depends(require_role("teacher", "admin")),
    db: Session = Depends(get_db)
):
    """Most recently submitted grades by this teacher."""
    rows = db.query(models.Grade, models.User, models.Course).join(
        models.User, models.Grade.student_id == models.User.id
    ).join(
        models.Course, models.Grade.course_id == models.Course.id
    ).filter(
        models.Grade.teacher_id == current_user.id
    ).order_by(models.Grade.created_at.desc()).limit(limit).all()

    return [
        {
            "student": user.full_name,
            "subject": course.code,
            "grade":   grade.grade_letter or "N/A",
            "date":    grade.created_at.strftime("%b %d, %Y"),
        }
        for grade, user, course in rows
    ]


@app.post("/attendance/bulk", tags=["Teacher", "Attendance"])
def mark_attendance_bulk(
    payload: schemas.AttendanceBulkCreate,
    current_user: models.User = Depends(require_role("teacher", "admin")),
    db: Session = Depends(get_db)
):
    """Mark attendance for an entire class in one call."""
    created = 0
    for rec in payload.records:
        existing = db.query(models.Attendance).filter(
            models.Attendance.student_id == rec["student_id"],
            models.Attendance.course_id  == payload.course_id,
            models.Attendance.date       == payload.date
        ).first()
        if existing:
            existing.present   = rec.get("present", True)
            existing.marked_by = current_user.id
        else:
            a = models.Attendance(
                student_id = rec["student_id"],
                course_id  = payload.course_id,
                date       = payload.date,
                present    = rec.get("present", True),
                marked_by  = current_user.id,
            )
            db.add(a)
            created += 1
    db.commit()
    return {"message": f"Attendance recorded.", "created": created}


# ══════════════════════════════════════════════
#  ADMIN ROUTES
# ══════════════════════════════════════════════

@app.get("/admin/dashboard", tags=["Admin"])
def admin_dashboard(
    current_user: models.User = Depends(require_role("admin")),
    db: Session = Depends(get_db)
):
    total_students = db.query(func.count(models.User.id)).filter(models.User.role == "student").scalar()
    total_teachers = db.query(func.count(models.User.id)).filter(models.User.role == "teacher").scalar()
    total_courses  = db.query(func.count(models.Course.id)).scalar()

    att_rows = db.query(models.Attendance).all()
    avg_att  = round(sum(1 for r in att_rows if r.present) / len(att_rows) * 100, 1) if att_rows else 0.0

    return {
        "total_students": total_students,
        "total_teachers": total_teachers,
        "total_courses":  total_courses,
        "avg_attendance": avg_att,
    }


@app.get("/admin/users", response_model=List[schemas.UserListItem], tags=["Admin"])
def list_users(
    role: Optional[str]   = None,
    search: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    current_user: models.User = Depends(require_role("admin")),
    db: Session = Depends(get_db)
):
    """List all users with optional role filter and search."""
    query = db.query(models.User)
    if role:
        query = query.filter(models.User.role == role)
    if search:
        query = query.filter(models.User.full_name.ilike(f"%{search}%"))
    return query.offset(skip).limit(limit).all()


@app.patch("/admin/users/{user_id}/status", tags=["Admin"])
def update_user_status(
    user_id: int,
    payload: schemas.UserStatusUpdate,
    current_user: models.User = Depends(require_role("admin")),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).get(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    user.status = payload.status
    db.commit()
    return {"message": f"User {user.full_name} status updated to {payload.status}"}


@app.delete("/admin/users/{user_id}", tags=["Admin"])
def delete_user(
    user_id: int,
    current_user: models.User = Depends(require_role("admin")),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).get(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    db.delete(user)
    db.commit()
    return {"message": f"User deleted."}


@app.get("/admin/reports", tags=["Admin"])
def admin_reports(
    current_user: models.User = Depends(require_role("admin")),
    db: Session = Depends(get_db)
):
    """Department-level performance and enrollment breakdown."""
    courses = db.query(models.Course).all()
    dept_stats = {}

    for course in courses:
        dept = course.department or "Other"
        if dept not in dept_stats:
            dept_stats[dept] = {"total_avg": [], "enrollments": 0}
        dept_stats[dept]["enrollments"] += db.query(func.count(models.Enrollment.id)).filter(
            models.Enrollment.course_id == course.id
        ).scalar()
        grades = db.query(models.Grade).filter(models.Grade.course_id == course.id).all()
        for g in grades:
            avg = calc_weighted_avg(g.assignment, g.midterm, g.final_exam)
            if avg:
                dept_stats[dept]["total_avg"].append(avg)

    dept_perf = []
    for dept, data in dept_stats.items():
        avgs = data["total_avg"]
        dept_perf.append({
            "label": dept,
            "val":   round(sum(avgs) / len(avgs), 1) if avgs else 0,
            "enrollments": data["enrollments"],
        })

    return {
        "dept_performance": dept_perf,
        "enrollment_breakdown": dept_perf,  # reuse for pie chart
    }


# ══════════════════════════════════════════════
#  COURSES (shared)
# ══════════════════════════════════════════════

@app.get("/courses", response_model=List[schemas.CourseOut], tags=["Courses"])
def list_courses(
    db: Session = Depends(get_db),
    _=Depends(get_current_user)
):
    return db.query(models.Course).all()


@app.post("/courses", response_model=schemas.CourseOut, status_code=201, tags=["Courses"])
def create_course(
    code: str, name: str, department: str = None, credits: int = 3,
    teacher_id: int = None,
    current_user: models.User = Depends(require_role("admin")),
    db: Session = Depends(get_db)
):
    if db.query(models.Course).filter(models.Course.code == code).first():
        raise HTTPException(409, "Course code already exists.")
    course = models.Course(code=code, name=name, department=department,
                           credits=credits, teacher_id=teacher_id)
    db.add(course)
    db.commit()
    db.refresh(course)
    return course

# ══════════════════════════════════════════════
#  TODO ROUTES
# ══════════════════════════════════════════════

def serialize_todo(t, current_user_id):
    now = datetime.now()
    overdue = False
    if t.deadline and not t.completed:
        dl = t.deadline.replace(tzinfo=None) if t.deadline.tzinfo else t.deadline
        overdue = dl < now
    assigned_by_name = None
    if t.assigned_by:
        assigner = t.assigner
        if assigner:
            assigned_by_name = assigner.full_name
    return {
        "id": t.id,
        "title": t.title,
        "description": t.description,
        "deadline": t.deadline.isoformat() if t.deadline else None,
        "completed": t.completed,
        "overdue": overdue,
        "is_assigned": t.is_assigned,
        "assigned_by_name": assigned_by_name,
        "created_at": t.created_at.isoformat()
    }

@app.get("/todos", tags=["Todo"])
def get_todos(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Personal todos
    personal = db.query(models.Todo).filter(
        models.Todo.user_id == current_user.id,
        models.Todo.is_assigned == False
    ).order_by(models.Todo.created_at.desc()).all()
    # Assigned todos
    assigned = db.query(models.Todo).filter(
        models.Todo.assigned_to == current_user.id,
        models.Todo.is_assigned == True
    ).order_by(models.Todo.created_at.desc()).all()
    return [serialize_todo(t, current_user.id) for t in personal + assigned]

@app.post("/todos", tags=["Todo"])
def create_todo(
    title: str,
    description: str = None,
    deadline: str = None,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    dl = None
    if deadline:
        try: dl = datetime.fromisoformat(deadline)
        except: pass
    todo = models.Todo(user_id=current_user.id, title=title, description=description, deadline=dl)
    db.add(todo)
    db.commit()
    db.refresh(todo)
    return serialize_todo(todo, current_user.id)

@app.post("/todos/assign", tags=["Todo"])
def assign_todo(
    title: str,
    student_id: int,
    description: str = None,
    deadline: str = None,
    current_user: models.User = Depends(require_role("teacher", "admin")),
    db: Session = Depends(get_db)
):
    """Teacher assigns a task to a student."""
    student = db.query(models.User).get(student_id)
    if not student or student.role != "student":
        raise HTTPException(404, "Student not found")
    dl = None
    if deadline:
        try: dl = datetime.fromisoformat(deadline)
        except: pass
    todo = models.Todo(
        user_id=current_user.id,
        assigned_to=student_id,
        assigned_by=current_user.id,
        is_assigned=True,
        title=title,
        description=description,
        deadline=dl
    )
    db.add(todo)
    db.commit()
    db.refresh(todo)
    return serialize_todo(todo, current_user.id)

@app.get("/todos/assigned-by-me", tags=["Todo"])
def todos_assigned_by_me(
    current_user: models.User = Depends(require_role("teacher", "admin")),
    db: Session = Depends(get_db)
):
    """Tasks assigned by this teacher to students."""
    todos = db.query(models.Todo).filter(
        models.Todo.assigned_by == current_user.id
    ).order_by(models.Todo.created_at.desc()).all()
    return [serialize_todo(t, current_user.id) for t in todos]

@app.patch("/todos/{todo_id}/complete", tags=["Todo"])
def complete_todo(todo_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    todo = db.query(models.Todo).filter(
        models.Todo.id == todo_id
    ).filter(
        (models.Todo.user_id == current_user.id) | (models.Todo.assigned_to == current_user.id)
    ).first()
    if not todo:
        raise HTTPException(404, "Todo not found")
    todo.completed = not todo.completed
    db.commit()
    return {"completed": todo.completed, "praise": todo.completed and current_user.role == "student"}

@app.delete("/todos/{todo_id}", tags=["Todo"])
def delete_todo(todo_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    todo = db.query(models.Todo).filter(
        models.Todo.id == todo_id,
        models.Todo.user_id == current_user.id
    ).first()
    if not todo:
        raise HTTPException(404, "Todo not found")
    db.delete(todo)
    db.commit()
    return {"message": "Deleted"}
# ── Health check ───────────────────────────
@app.get("/health", tags=["System"])
def health():
    return {"status": "ok", "service": "EduNexus API"}

import csv, io

@app.post("/admin/bulk-import")
async def bulk_import_users(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only CSV files allowed")
    
    contents = await file.read()
    decoded = contents.decode('utf-8-sig')  # handles BOM in Excel CSVs
    reader = csv.DictReader(io.StringIO(decoded))
    
    created = []
    skipped = []
    errors  = []
    
    DEFAULT_PASSWORD = "Welcome@123"
    
    for i, row in enumerate(reader, start=2):  # start=2 because row 1 is header
        name  = row.get('full_name', '').strip()
        email = row.get('email', '').strip().lower()
        role  = row.get('role', 'student').strip().lower()
        
        # Validate
        if not name or not email:
            errors.append(f"Row {i}: Missing name or email")
            continue
        if role not in ['student', 'teacher', 'admin']:
            errors.append(f"Row {i}: Invalid role '{role}' for {email}")
            continue
        if '@' not in email:
            errors.append(f"Row {i}: Invalid email '{email}'")
            continue
        
        # Check if already exists
        existing = db.query(models.User).filter(models.User.email == email).first()
        if existing:
            skipped.append(email)
            continue
        
        # Create user
        hashed = hash_password(DEFAULT_PASSWORD)
        user = models.User(
            full_name=name,
            email=email,
            password=hashed,
            role=role,
            status="active"
)
        db.add(user)

        db.flush()
        if role == "student":
            count = db.query(func.count(models.StudentProfile.id)).scalar() + 1
            db.add(models.StudentProfile(
                user_id=user.id,
                student_id=f"STU-{datetime.now().year}-{count:04d}"
            ))
        elif role == "teacher":
            count = db.query(func.count(models.TeacherProfile.id)).scalar() + 1
            db.add(models.TeacherProfile(
                user_id=user.id,
                employee_id=f"TCH-{datetime.now().year}-{count:04d}"
            ))

        created.append(email)
    
    db.commit()
    
    return {
        "created": len(created),
        "skipped": len(skipped),
        "errors": errors,
        "created_list": created,
        "skipped_list": skipped,
        "default_password": DEFAULT_PASSWORD
    }