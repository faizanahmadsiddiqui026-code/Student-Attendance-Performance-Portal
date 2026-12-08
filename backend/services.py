"""Business Logic layer. Reuses the unit-tested rules from sapp.py (Experiment 10)."""
from collections import defaultdict
from datetime import date
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from sapp import (AccessDenied, attendance_percentage, can_edit_attendance,
                  is_defaulter, validate_marks)

from .models import (Assessment, AttendanceRecord, Course, Enrollment, MarkRecord, User)

# FR-14: grade bands (percentage cut-offs)
GRADE_BANDS = [(90, "A+"), (80, "A"), (70, "B+"), (60, "B"), (50, "C"), (40, "D")]


def grade_for(percentage: float) -> str:
    for cutoff, grade in GRADE_BANDS:
        if percentage >= cutoff:
            return grade
    return "F"


# ---------- access helpers ----------
def get_course_or_404(db: Session, course_id: int) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found")
    return course


def check_teacher_owns(course: Course, teacher: User):
    """BR-2: only the assigned teacher may mark attendance or marks."""
    if course.teacher_id != teacher.id:
        raise HTTPException(403, "You are not assigned to this course")


def enrolled_students(db: Session, course_id: int):
    return (db.query(User).join(Enrollment, Enrollment.student_id == User.id)
            .filter(Enrollment.course_id == course_id, User.active.is_(True))
            .order_by(User.roll_no, User.name).all())


def is_enrolled(db: Session, course_id: int, student_id: int) -> bool:
    return db.query(Enrollment).filter_by(course_id=course_id, student_id=student_id).first() is not None


# ---------- attendance ----------
def classes_held(db: Session, course_id: int) -> int:
    return db.query(AttendanceRecord.class_date).filter_by(course_id=course_id).distinct().count()


def attendance_summary(db: Session, course_id: int, student_id: int) -> dict:
    """FR-9 and FR-10: percentage and defaulter flag for one student in one course."""
    held = classes_held(db, course_id)
    attended = db.query(AttendanceRecord).filter_by(
        course_id=course_id, student_id=student_id, status="P").count()
    pct = attendance_percentage(attended, held)
    return {"attended": attended, "held": held, "percentage": pct,
            "defaulter": is_defaulter(pct) and held > 0}


def mark_attendance(db: Session, teacher: User, course_id: int, class_date: date, entries: dict):
    course = get_course_or_404(db, course_id)
    check_teacher_owns(course, teacher)
    if not course.active:
        raise HTTPException(400, "Course is not active")
    if not entries:
        raise HTTPException(400, "No attendance entries were sent")
    try:
        if not can_edit_attendance(class_date, date.today()):  # BR-4
            raise ValueError("Attendance can only be marked or edited within 7 days of the class date")
        enrolled_ids = {s.id for s in enrolled_students(db, course_id)}
        for student_id, status in entries.items():
            if student_id not in enrolled_ids:
                raise ValueError(f"Student {student_id} is not enrolled in this course")
            if status not in ("P", "A"):
                raise ValueError("Status must be P (Present) or A (Absent)")
    except ValueError as exc:
        raise HTTPException(400, str(exc))

    for student_id, status in entries.items():  # FR-8: update instead of duplicate
        row = db.query(AttendanceRecord).filter_by(
            course_id=course_id, student_id=student_id, class_date=class_date).first()
        if row:
            row.status = status
        else:
            db.add(AttendanceRecord(course_id=course_id, student_id=student_id,
                                    class_date=class_date, status=status))
    db.commit()


# ---------- marks ----------
def enter_marks(db: Session, teacher: User, assessment_id: int, entries: dict):
    assessment = db.get(Assessment, assessment_id)
    if assessment is None:
        raise HTTPException(404, "Assessment not found")
    course = get_course_or_404(db, assessment.course_id)
    check_teacher_owns(course, teacher)
    checked = {}
    try:
        for student_id, value in entries.items():
            if not is_enrolled(db, course.id, student_id):
                raise ValueError(f"Student {student_id} is not enrolled in this course")
            checked[student_id] = validate_marks(value, assessment.max_marks)  # BR-3
    except ValueError as exc:
        raise HTTPException(400, str(exc))

    for student_id, value in checked.items():
        row = db.query(MarkRecord).filter_by(assessment_id=assessment_id, student_id=student_id).first()
        if row:
            row.marks = value
        else:
            db.add(MarkRecord(assessment_id=assessment_id, student_id=student_id, marks=value))
    db.commit()


def marks_summary(db: Session, course_id: int, student_id: int) -> dict:
    """FR-13 and FR-14: total, percentage and grade for one student in one course."""
    rows = (db.query(Assessment, MarkRecord)
            .join(MarkRecord, MarkRecord.assessment_id == Assessment.id)
            .filter(Assessment.course_id == course_id, MarkRecord.student_id == student_id).all())
    got = sum(m.marks for _, m in rows)
    out_of = sum(a.max_marks for a, _ in rows)
    pct = round(got / out_of * 100, 2) if out_of else 0.0
    return {"obtained": got, "out_of": out_of, "percentage": pct,
            "grade": grade_for(pct) if out_of else "-",
            "items": [{"assessment": a.name, "type": a.type, "max_marks": a.max_marks,
                       "marks": m.marks} for a, m in rows]}


# ---------- combined views ----------
def student_course_row(db: Session, course: Course, student_id: int) -> dict:
    att = attendance_summary(db, course.id, student_id)
    mk = marks_summary(db, course.id, student_id)
    return {"course_id": course.id, "code": course.code, "name": course.name,
            "attendance": att, "marks": mk}


def student_alerts(rows: list) -> list:
    """FR-19: an alert for every course where attendance is below the threshold."""
    return [f"Attendance in {r['code']} is {r['attendance']['percentage']}%, below 75%."
            for r in rows if r["attendance"]["defaulter"]]


def course_report(db: Session, course: Course) -> list:
    """One row per enrolled student: attendance and marks (FR-16, FR-17)."""
    rows = []
    for s in enrolled_students(db, course.id):
        att = attendance_summary(db, course.id, s.id)
        mk = marks_summary(db, course.id, s.id)
        rows.append({"student_id": s.id, "roll_no": s.roll_no, "name": s.name,
                     "semester": s.semester, "attended": att["attended"], "held": att["held"],
                     "attendance_pct": att["percentage"], "defaulter": att["defaulter"],
                     "marks_pct": mk["percentage"], "grade": mk["grade"]})
    return rows


def defaulter_report(db: Session, course_id: Optional[int] = None) -> list:
    courses = [get_course_or_404(db, course_id)] if course_id else \
        db.query(Course).filter(Course.active.is_(True)).order_by(Course.code).all()
    out = []
    for c in courses:
        for r in course_report(db, c):
            if r["defaulter"]:
                out.append({"course": c.code, "course_name": c.name, **r})
    return out


def classwise_report(db: Session) -> list:
    """Class-wise = students grouped by semester, with their average attendance."""
    groups = defaultdict(list)
    for c in db.query(Course).filter(Course.active.is_(True)).all():
        for r in course_report(db, c):
            groups[r["semester"]].append(r)
    out = []
    for sem in sorted(groups, key=lambda x: (x is None, x)):
        rows = groups[sem]
        out.append({"semester": sem, "records": len(rows),
                    "avg_attendance": round(sum(r["attendance_pct"] for r in rows) / len(rows), 2),
                    "avg_marks": round(sum(r["marks_pct"] for r in rows) / len(rows), 2),
                    "defaulters": sum(1 for r in rows if r["defaulter"])})
    return out
