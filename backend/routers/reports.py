"""FR-17, FR-18: summary, class-wise and defaulter reports, with PDF and CSV export."""
import csv
import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from .. import services
from ..database import get_db
from ..deps import require_role
from ..models import Course, User

router = APIRouter(prefix="/api/reports", tags=["reports"])

COLUMNS = [("roll_no", "Roll No"), ("name", "Name"), ("attended", "Attended"), ("held", "Held"),
           ("attendance_pct", "Attendance %"), ("defaulter", "Defaulter"),
           ("marks_pct", "Marks %"), ("grade", "Grade")]


@router.get("/course-wise")
def course_wise(admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    out = []
    for c in db.query(Course).filter(Course.active.is_(True)).order_by(Course.code).all():
        rows = services.course_report(db, c)
        n = len(rows)
        out.append({"course_id": c.id, "code": c.code, "name": c.name,
                    "teacher": c.teacher.name if c.teacher else None, "students": n,
                    "classes_held": services.classes_held(db, c.id),
                    "avg_attendance": round(sum(r["attendance_pct"] for r in rows) / n, 2) if n else 0,
                    "avg_marks": round(sum(r["marks_pct"] for r in rows) / n, 2) if n else 0,
                    "defaulters": sum(1 for r in rows if r["defaulter"])})
    return out


@router.get("/class-wise")
def class_wise(admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    return services.classwise_report(db)


@router.get("/defaulters")
def defaulters(course_id: Optional[int] = None, admin: User = Depends(require_role("admin")),
               db: Session = Depends(get_db)):
    return services.defaulter_report(db, course_id)


def build_csv(rows) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([label for _, label in COLUMNS])
    for r in rows:
        writer.writerow([("Yes" if r[k] else "No") if k == "defaulter" else r[k] for k, _ in COLUMNS])
    return buf.getvalue().encode("utf-8")


def build_pdf(title: str, rows) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), title=title)
    data = [[label for _, label in COLUMNS]]
    for r in rows:
        data.append([("Yes" if r[k] else "No") if k == "defaulter" else str(r[k]) for k, _ in COLUMNS])
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3a5f")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5f9")]),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    styles = getSampleStyleSheet()
    doc.build([Paragraph(title, styles["Title"]), Spacer(1, 12), table])
    return buf.getvalue()


@router.get("/export/{course_id}")
def export_course(course_id: int, fmt: str = "csv", user: User = Depends(require_role("admin", "teacher")),
                  db: Session = Depends(get_db)):
    """FR-18: the downloaded file has the same rows as the on-screen class report."""
    course = services.get_course_or_404(db, course_id)
    if user.role == "teacher":
        services.check_teacher_owns(course, user)
    rows = services.course_report(db, course)
    if fmt == "csv":
        return Response(build_csv(rows), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{course.code}_report.csv"'})
    if fmt == "pdf":
        pdf = build_pdf(f"{course.code} - {course.name}: attendance and marks", rows)
        return Response(pdf, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{course.code}_report.pdf"'})
    raise HTTPException(400, "fmt must be csv or pdf")
