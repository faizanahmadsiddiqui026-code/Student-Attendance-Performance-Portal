"""FR-6 to FR-8, FR-11, FR-12, FR-16: teacher marks attendance and enters marks."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import services
from ..database import get_db
from ..deps import require_role
from ..models import Assessment, AttendanceRecord, Course, MarkRecord, User
from ..schemas import AssessmentIn, AttendanceIn, MarksIn

router = APIRouter(prefix="/api/teacher", tags=["teacher"])
teacher_only = require_role("teacher")


def own_course(db: Session, course_id: int, teacher: User) -> Course:
    course = services.get_course_or_404(db, course_id)
    services.check_teacher_owns(course, teacher)  # FR-16: only assigned courses
    return course


@router.get("/courses")
def my_courses(teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    courses = db.query(Course).filter_by(teacher_id=teacher.id, active=True).order_by(Course.code).all()
    return [{"id": c.id, "code": c.code, "name": c.name, "semester": c.semester,
             "students": len(services.enrolled_students(db, c.id)),
             "classes_held": services.classes_held(db, c.id)} for c in courses]


@router.get("/courses/{course_id}/attendance")
def attendance_sheet(course_id: int, class_date: date, teacher: User = Depends(teacher_only),
                     db: Session = Depends(get_db)):
    """The student list for a date, with any entries that already exist (no duplicates)."""
    course = own_course(db, course_id, teacher)
    students = services.enrolled_students(db, course.id)
    existing = {r.student_id: r.status for r in db.query(AttendanceRecord).filter_by(
        course_id=course.id, class_date=class_date).all()}
    return {"course": course.code, "class_date": class_date.isoformat(),
            "editable": services.can_edit_attendance(class_date, date.today()),
            "already_marked": bool(existing),
            "students": [{"id": s.id, "roll_no": s.roll_no, "name": s.name,
                          "status": existing.get(s.id, "P")} for s in students]}


@router.post("/courses/{course_id}/attendance")
def submit_attendance(course_id: int, body: AttendanceIn, teacher: User = Depends(teacher_only),
                      db: Session = Depends(get_db)):
    services.mark_attendance(db, teacher, course_id, body.class_date, body.entries)
    return {"message": "Attendance saved", "saved": len(body.entries)}


@router.get("/courses/{course_id}/assessments")
def list_assessments(course_id: int, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    own_course(db, course_id, teacher)
    rows = db.query(Assessment).filter_by(course_id=course_id).order_by(Assessment.id).all()
    return [{"id": a.id, "name": a.name, "type": a.type, "max_marks": a.max_marks,
             "weightage": a.weightage} for a in rows]


@router.post("/courses/{course_id}/assessments", status_code=201)
def create_assessment(course_id: int, body: AssessmentIn, teacher: User = Depends(teacher_only),
                      db: Session = Depends(get_db)):
    own_course(db, course_id, teacher)
    a = Assessment(course_id=course_id, **body.model_dump())
    db.add(a)
    db.commit()
    return {"id": a.id, "name": a.name, "type": a.type, "max_marks": a.max_marks}


@router.get("/assessments/{assessment_id}/marks")
def marks_sheet(assessment_id: int, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    a = db.get(Assessment, assessment_id)
    if a is None:
        raise HTTPException(404, "Assessment not found")
    own_course(db, a.course_id, teacher)
    existing = {m.student_id: m.marks for m in db.query(MarkRecord).filter_by(assessment_id=a.id).all()}
    return {"assessment": a.name, "max_marks": a.max_marks,
            "students": [{"id": s.id, "roll_no": s.roll_no, "name": s.name,
                          "marks": existing.get(s.id)}
                         for s in services.enrolled_students(db, a.course_id)]}


@router.post("/assessments/{assessment_id}/marks")
def submit_marks(assessment_id: int, body: MarksIn, teacher: User = Depends(teacher_only),
                 db: Session = Depends(get_db)):
    services.enter_marks(db, teacher, assessment_id, body.entries)
    return {"message": "Marks saved", "saved": len(body.entries)}


@router.get("/courses/{course_id}/report")
def class_report(course_id: int, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    course = own_course(db, course_id, teacher)
    return {"course": course.code, "name": course.name, "rows": services.course_report(db, course)}
