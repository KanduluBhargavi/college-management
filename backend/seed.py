"""
seed.py — Populate the EduNexus PostgreSQL database with sample data.

Run ONCE after creating your database:
    cd backend
    python seed.py

This creates:
  • 1 admin
  • 2 teachers (with profiles)
  • 5 students (with profiles)
  • 4 courses
  • Enrollments, schedules, attendance records, and grades
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from database import SessionLocal, engine
import models
from auth import hash_password
from datetime import date, time, timedelta
import random

# Create all tables first
models.Base.metadata.create_all(bind=engine)

db = SessionLocal()

def seed():
    print("🌱 Seeding EduNexus database...")

    # ── Clean existing data ────────────────
    db.query(models.Attendance).delete()
    db.query(models.Grade).delete()
    db.query(models.Enrollment).delete()
    db.query(models.Schedule).delete()
    db.query(models.Course).delete()
    db.query(models.StudentProfile).delete()
    db.query(models.TeacherProfile).delete()
    db.query(models.User).delete()
    db.commit()
    print("  ✓ Cleared existing data")

    # ── Admin ──────────────────────────────
    admin = models.User(
        full_name="Mike Admin",
        email="admin@edunexus.edu",
        password=hash_password("admin1234"),
        role="admin"
    )
    db.add(admin)
    db.flush()
    print(f"  ✓ Admin created: {admin.email}")

    # ── Teachers ───────────────────────────
    teachers_data = [
        {
            "name": "Dr. Robert Chen", "email": "rchen@edunexus.edu",
            "dept": "Computer Science", "office": "Block D, Room 204",
            "hours": "Mon/Wed 3–5 PM", "emp_id": "TCH-2019-0001"
        },
        {
            "name": "Prof. Sarah Kim", "email": "skim@edunexus.edu",
            "dept": "Mathematics", "office": "Block B, Room 110",
            "hours": "Tue/Thu 2–4 PM", "emp_id": "TCH-2021-0002"
        },
    ]
    teachers = []
    for t in teachers_data:
        user = models.User(full_name=t["name"], email=t["email"],
                           password=hash_password("teacher123"), role="teacher")
        db.add(user)
        db.flush()
        profile = models.TeacherProfile(
            user_id=user.id, employee_id=t["emp_id"],
            department=t["dept"], office=t["office"], office_hours=t["hours"]
        )
        db.add(profile)
        teachers.append(user)
        print(f"  ✓ Teacher created: {user.email}")
    db.flush()

    # ── Students ───────────────────────────
    students_data = [
        {"name": "Alice Johnson", "email": "alice@edunexus.edu", "dept": "Computer Science", "year": 2},
        {"name": "Bob Smith",     "email": "bob@edunexus.edu",   "dept": "Computer Science", "year": 1},
        {"name": "Carol White",   "email": "carol@edunexus.edu", "dept": "Mathematics",      "year": 3},
        {"name": "David Lee",     "email": "david@edunexus.edu", "dept": "Computer Science", "year": 2},
        {"name": "Emma Davis",    "email": "emma@edunexus.edu",  "dept": "Computer Science", "year": 1},
    ]
    students = []
    for i, s in enumerate(students_data, 1):
        user = models.User(full_name=s["name"], email=s["email"],
                           password=hash_password("student123"), role="student")
        db.add(user)
        db.flush()
        profile = models.StudentProfile(
            user_id=user.id,
            student_id=f"STU-2024-{i:04d}",
            department=s["dept"], year=s["year"],
            semester="Spring 2025",
            advisor=teachers[0].full_name if s["dept"] == "Computer Science" else teachers[1].full_name,
            credits=18 * (s["year"] - 1) + random.randint(6, 18)
        )
        db.add(profile)
        students.append(user)
        print(f"  ✓ Student created: {user.email}")
    db.flush()

    # ── Courses ────────────────────────────
    courses_data = [
        {"code": "CS101", "name": "Intro to Computing",   "dept": "Computer Science", "credits": 3, "teacher": teachers[0]},
        {"code": "CS201", "name": "Data Structures",      "dept": "Computer Science", "credits": 3, "teacher": teachers[0]},
        {"code": "MATH101","name": "Calculus I",           "dept": "Mathematics",      "credits": 4, "teacher": teachers[1]},
        {"code": "ENG101", "name": "Technical Writing",   "dept": "English",          "credits": 2, "teacher": teachers[1]},
    ]
    courses = []
    for c in courses_data:
        course = models.Course(
            code=c["code"], name=c["name"], department=c["dept"],
            credits=c["credits"], teacher_id=c["teacher"].id
        )
        db.add(course)
        courses.append(course)
    db.flush()
    print(f"  ✓ {len(courses)} courses created")

    # ── Schedules ──────────────────────────
    schedule_data = [
        # CS101
        {"course": courses[0], "day": "Mon", "start": time(9,0),  "end": time(10,30), "room": "Lab A, Room 201"},
        {"course": courses[0], "day": "Wed", "start": time(9,0),  "end": time(10,30), "room": "Lab A, Room 201"},
        # CS201
        {"course": courses[1], "day": "Tue", "start": time(10,0), "end": time(11,30), "room": "Lab B, Room 102"},
        {"course": courses[1], "day": "Thu", "start": time(10,0), "end": time(11,30), "room": "Lab B, Room 102"},
        # MATH101
        {"course": courses[2], "day": "Mon", "start": time(11,0), "end": time(12,30), "room": "Block B, Room 112"},
        {"course": courses[2], "day": "Wed", "start": time(11,0), "end": time(12,30), "room": "Block B, Room 112"},
        # ENG101
        {"course": courses[3], "day": "Fri", "start": time(9,0),  "end": time(10,30), "room": "Block C, Room 305"},
    ]
    for s in schedule_data:
        db.add(models.Schedule(
            course_id=s["course"].id, day=s["day"],
            start_time=s["start"], end_time=s["end"], room=s["room"]
        ))
    db.flush()
    print(f"  ✓ {len(schedule_data)} schedule slots created")

    # ── Enrollments ────────────────────────
    # CS students → CS101, CS201, ENG101
    # MATH students → MATH101, ENG101
    enrollments = []
    for student in students:
        profile = db.query(models.StudentProfile).filter_by(user_id=student.id).first()
        if profile.department == "Computer Science":
            enrolled_courses = [courses[0], courses[1], courses[3]]  # CS101, CS201, ENG101
        else:
            enrolled_courses = [courses[2], courses[3]]  # MATH101, ENG101

        for course in enrolled_courses:
            enr = models.Enrollment(student_id=student.id, course_id=course.id)
            db.add(enr)
            enrollments.append((student, course))
    db.flush()
    print(f"  ✓ {len(enrollments)} enrollment records created")

    # ── Attendance (last 30 days) ──────────
    today = date.today()
    att_count = 0
    for student, course in enrollments:
        for days_ago in range(30, 0, -1):
            d = today - timedelta(days=days_ago)
            if d.weekday() >= 5:  # skip weekends
                continue
            # Simulate realistic attendance: 80–95% present
            present = random.random() > 0.15
            db.add(models.Attendance(
                student_id=student.id, course_id=course.id,
                date=d, present=present, marked_by=teachers[0].id
            ))
            att_count += 1
    db.flush()
    print(f"  ✓ {att_count} attendance records created")

    # ── Grades ─────────────────────────────
    def rand_grade(low=55, high=98):
        return round(random.uniform(low, high), 1)

    grade_count = 0
    for student, course in enrollments:
        assign = rand_grade(60, 98)
        mid    = rand_grade(55, 95)
        final  = rand_grade(50, 98)
        avg    = round(assign * 0.3 + mid * 0.3 + final * 0.4, 2)

        def letter(a):
            if a >= 90: return "A"
            if a >= 85: return "A-"
            if a >= 80: return "B+"
            if a >= 75: return "B"
            if a >= 70: return "B-"
            if a >= 60: return "C"
            return "F"

        db.add(models.Grade(
            student_id=student.id, course_id=course.id,
            teacher_id=course.teacher_id,
            assignment=assign, midterm=mid, final_exam=final,
            grade_letter=letter(avg)
        ))
        grade_count += 1
    db.flush()
    print(f"  ✓ {grade_count} grade records created")

    db.commit()
    print("\n✅ Seeding complete!")
    print("\nTest accounts (all passwords below):")
    print("  Admin:    admin@edunexus.edu   /  admin1234")
    print("  Teacher:  rchen@edunexus.edu   /  teacher123")
    print("  Teacher:  skim@edunexus.edu    /  teacher123")
    print("  Student:  alice@edunexus.edu   /  student123")
    print("  Student:  bob@edunexus.edu     /  student123")
    print("  (and 3 more students with password: student123)")

if __name__ == "__main__":
    try:
        seed()
    except Exception as e:
        db.rollback()
        print(f"\n❌ Seeding failed: {e}")
        raise
    finally:
        db.close()