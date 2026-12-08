"""FR-3, FR-4: admin manages users, courses and enrollments."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_role
from ..models import AttendanceRecord, Course, Enrollment, User
from ..schemas import CourseIn, CourseUpdate, EnrollIn, UserIn, UserUpdate
from ..security import hash_password

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_role("admin"))])


def user_row(u: User) -> dict:
    return {"id": u.id, "username": u.username, "name": u.name, "email": u.email, "role": u.role,
            "active": u.active, "roll_no": u.roll_no, "semester": u.semester,
            "employee_id": u.employee_id, "department": u.department}


def course_row(db: Session, c: Course) -> dict:
    return {"id": c.id, "code": c.code, "name": c.name, "credits": c.credits, "semester": c.semester,
            "active": c.active, "teacher_id": c.teacher_id,
            "teacher_name": c.teacher.name if c.teacher else None,
            "students": db.query(Enrollment).filter_by(course_id=c.id).count()}


def check_teacher(db: Session, teacher_id):
    if teacher_id is None:
        return
    t = db.get(User, teacher_id)
    if t is None or t.role != "teacher" or not t.active:
        raise HTTPException(400, "teacher_id must be an active teacher")


# ---------- users ----------
@router.get("/users")
def list_users(role: str = None, db: Session = Depends(get_db)):
    q = db.query(User)
    if role:
        q = q.filter_by(role=role)
    return [user_row(u) for u in q.order_by(User.role, User.name).all()]


@router.post("/users", status_code=201)
def create_user(body: UserIn, db: Session = Depends(get_db)):
    if db.query(User).filter_by(username=body.username).first():
        raise HTTPException(400, "Username already exists")
    data = body.model_dump(exclude={"password"})
    user = User(**data, password_hash=hash_password(body.password), active=True)
    db.add(user)
    db.commit()
    return user_row(user)


@router.put("/users/{user_id}")
def update_user(user_id: int, body: UserUpdate, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    data = body.model_dump(exclude_unset=True)
    if "password" in data:
        user.password_hash = hash_password(data.pop("password"))
    for key, value in data.items():
        setattr(user, key, value)
    db.commit()
    return user_row(user)


@router.delete("/users/{user_id}")
def deactivate_user(user_id: int, admin: User = Depends(require_role("admin")),
                    db: Session = Depends(get_db)):
    """FR-3: users are deactivated, never deleted, so history is kept."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    if user.id == admin.id:
        raise HTTPException(400, "You cannot deactivate your own account")
    user.active = False
    db.commit()
    return user_row(user)


# ---------- courses ----------
@router.get("/courses")
def list_courses(db: Session = Depends(get_db)):
    return [course_row(db, c) for c in db.query(Course).order_by(Course.code).all()]


@router.post("/courses", status_code=201)
def create_course(body: CourseIn, db: Session = Depends(get_db)):
    if db.query(Course).filter_by(code=body.code).first():
        raise HTTPException(400, "Course code already exists")
    check_teacher(db, body.teacher_id)
    course = Course(**body.model_dump(), active=True)
    db.add(course)
    db.commit()
    return course_row(db, course)


@router.put("/courses/{course_id}")
def update_course(course_id: int, body: CourseUpdate, db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found")
    data = body.model_dump(exclude_unset=True)
    if "teacher_id" in data:
        check_teacher(db, data["teacher_id"])  # FR-4: assign teacher
    for key, value in data.items():
        setattr(course, key, value)
    db.commit()
    return course_row(db, course)


# ---------- enrollments ----------
@router.get("/courses/{course_id}/students")
def course_students(course_id: int, db: Session = Depends(get_db)):
    rows = (db.query(User).join(Enrollment, Enrollment.student_id == User.id)
            .filter(Enrollment.course_id == course_id).order_by(User.roll_no).all())
    return [user_row(u) for u in rows]


@router.post("/courses/{course_id}/students")
def enroll_students(course_id: int, body: EnrollIn, db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found")
    if not course.active:  # BR-5
        raise HTTPException(400, "Students can only be enrolled in active courses")
    added = 0
    for sid in body.student_ids:
        s = db.get(User, sid)
        if s is None or s.role != "student" or not s.active:
            raise HTTPException(400, f"{sid} is not an active student")
        if not db.query(Enrollment).filter_by(course_id=course_id, student_id=sid).first():
            db.add(Enrollment(course_id=course_id, student_id=sid))
            added += 1
    db.commit()
    return {"enrolled": added}


@router.delete("/courses/{course_id}/students/{student_id}")
def unenroll_student(course_id: int, student_id: int, db: Session = Depends(get_db)):
    row = db.query(Enrollment).filter_by(course_id=course_id, student_id=student_id).first()
    if row is None:
        raise HTTPException(404, "Enrollment not found")
    db.delete(row)
    db.commit()
    return {"message": "Student removed from course"}


# ---------- dashboard ----------
@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    from ..services import defaulter_report
    return {
        "students": db.query(User).filter_by(role="student", active=True).count(),
        "teachers": db.query(User).filter_by(role="teacher", active=True).count(),
        "courses": db.query(Course).filter_by(active=True).count(),
        "attendance_records": db.query(AttendanceRecord).count(),
        "defaulters": len(defaulter_report(db)),
    }
