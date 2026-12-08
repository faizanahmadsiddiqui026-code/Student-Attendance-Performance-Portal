"""FR-10, FR-15, FR-19: a student sees only their own attendance, marks and alerts."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import services
from ..database import get_db
from ..deps import get_current_user
from ..models import AttendanceRecord, Course, Enrollment, User

router = APIRouter(prefix="/api/student", tags=["student"])


def overview_for(db: Session, student_id: int) -> dict:
    courses = (db.query(Course).join(Enrollment, Enrollment.course_id == Course.id)
               .filter(Enrollment.student_id == student_id, Course.active.is_(True))
               .order_by(Course.code).all())
    rows = [services.student_course_row(db, c, student_id) for c in courses]
    return {"courses": rows, "alerts": services.student_alerts(rows)}


def can_view(viewer: User, student_id: int, db: Session):
    """A student may only open their own data (FR-15). Teachers and admins may open students
    of their own courses / everyone."""
    if viewer.role == "student" and viewer.id != student_id:
        raise HTTPException(403, "You can only view your own data")
    if viewer.role == "teacher":
        shared = (db.query(Enrollment).join(Course, Course.id == Enrollment.course_id)
                  .filter(Enrollment.student_id == student_id, Course.teacher_id == viewer.id).first())
        if shared is None:
            raise HTTPException(403, "This student is not in your courses")


@router.get("/me/overview")
def my_overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "student":
        raise HTTPException(403, "Only students have this view")
    return overview_for(db, user.id)


@router.get("/{student_id}/overview")
def student_overview(student_id: int, viewer: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    can_view(viewer, student_id, db)
    student = db.get(User, student_id)
    if student is None or student.role != "student":
        raise HTTPException(404, "Student not found")
    return {"student": {"id": student.id, "name": student.name, "roll_no": student.roll_no},
            **overview_for(db, student_id)}


@router.get("/{student_id}/courses/{course_id}/attendance")
def attendance_log(student_id: int, course_id: int, viewer: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    can_view(viewer, student_id, db)
    if not services.is_enrolled(db, course_id, student_id):
        raise HTTPException(404, "Student is not enrolled in this course")
    rows = (db.query(AttendanceRecord).filter_by(course_id=course_id, student_id=student_id)
            .order_by(AttendanceRecord.class_date.desc()).all())
    return {"summary": services.attendance_summary(db, course_id, student_id),
            "log": [{"date": r.class_date.isoformat(), "status": r.status} for r in rows]}
