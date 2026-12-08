"""Fill the database with demo data so every screen has something to show.

Usage (from the project root):   python seed.py
Safe to re-run: it does nothing if an admin user already exists.

Demo logins (password in brackets):
    admin     (admin123)
    teacher1  (teacher123)   teacher2 (teacher123)
    student1 ... student12   (student123)
"""
import random
from datetime import date, timedelta

from backend.database import Base, SessionLocal, engine
from backend.models import (Assessment, AttendanceRecord, Course, Enrollment, MarkRecord, User)
from backend.security import hash_password

STUDENT_NAMES = ["Aman Verma", "Riya Sharma", "Kabir Singh", "Sana Khan", "Rohan Gupta",
                 "Ishita Yadav", "Arjun Mishra", "Zoya Ansari", "Dev Tiwari", "Neha Pandey",
                 "Imran Ali", "Priya Srivastava"]


def seed(db=None):
    own_session = db is None
    db = db or SessionLocal()
    Base.metadata.create_all(bind=engine)
    if db.query(User).filter_by(username="admin").first():
        print("Database already has data - nothing to do.")
        return
    random.seed(7)

    db.add(User(username="admin", name="Admin User", email="admin@college.edu", role="admin",
                password_hash=hash_password("admin123")))
    teachers = []
    for i, (name, dept) in enumerate([("Dr. Rao", "Computer Science"), ("Prof. Mehta", "Mathematics")], 1):
        t = User(username=f"teacher{i}", name=name, email=f"teacher{i}@college.edu", role="teacher",
                 employee_id=f"T{100 + i}", department=dept, password_hash=hash_password("teacher123"))
        db.add(t)
        teachers.append(t)
    students = []
    for i, name in enumerate(STUDENT_NAMES, 1):
        s = User(username=f"student{i}", name=name, email=f"student{i}@college.edu", role="student",
                 roll_no=f"25CSE{i:03d}", semester=5, password_hash=hash_password("student123"))
        db.add(s)
        students.append(s)
    db.flush()

    courses = [Course(code="CS301", name="Software Engineering", credits=4, semester=5, teacher_id=teachers[0].id),
               Course(code="CS302", name="Database Systems", credits=4, semester=5, teacher_id=teachers[0].id),
               Course(code="MA301", name="Discrete Mathematics", credits=3, semester=5, teacher_id=teachers[1].id)]
    db.add_all(courses)
    db.flush()
    for c in courses:
        for s in students:
            db.add(Enrollment(student_id=s.id, course_id=c.id))

    # Each student has a "habit" so some end up below 75% (defaulters).
    habit = {s.id: random.choice([0.95, 0.9, 0.85, 0.8, 0.7, 0.6]) for s in students}
    start = date.today() - timedelta(days=30)
    for c in courses:
        for day in range(12):  # 12 past classes per course
            d = start + timedelta(days=day * 2)
            for s in students:
                present = random.random() < habit[s.id]
                db.add(AttendanceRecord(course_id=c.id, student_id=s.id, class_date=d,
                                        status="P" if present else "A"))
        quiz = Assessment(course_id=c.id, name="Quiz 1", type="quiz", max_marks=10, weightage=10)
        mid = Assessment(course_id=c.id, name="Mid-term", type="mid-term", max_marks=30, weightage=30)
        db.add_all([quiz, mid])
        db.flush()
        for s in students:
            db.add(MarkRecord(assessment_id=quiz.id, student_id=s.id, marks=random.randint(4, 10)))
            db.add(MarkRecord(assessment_id=mid.id, student_id=s.id, marks=random.randint(12, 30)))
    db.commit()
    print("Demo data created. Log in as admin / admin123, teacher1 / teacher123, student1 / student123.")
    if own_session:
        db.close()


if __name__ == "__main__":
    seed()
