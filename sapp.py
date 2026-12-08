"""SAPP core logic: calculations, validation, in-memory database and services."""
from datetime import date

THRESHOLD = 75.0       # minimum attendance percentage (BR-1)
EDIT_WINDOW_DAYS = 7   # attendance can be edited for 7 days (BR-4)


# ---------- logic functions (unit level) ----------
def attendance_percentage(attended, held):
    if held == 0:
        return 0.0
    if attended < 0 or attended > held:
        raise ValueError("attended must be between 0 and held")
    return round(attended / held * 100, 2)


def is_defaulter(percentage, threshold=THRESHOLD):
    return percentage < threshold


def validate_marks(marks, max_marks):
    if isinstance(marks, bool) or not isinstance(marks, (int, float)):
        raise ValueError("marks must be a number")
    if marks < 0:
        raise ValueError("marks cannot be negative")
    if marks > max_marks:
        raise ValueError("marks exceed the maximum")
    return float(marks)


def can_edit_attendance(class_date, today, window_days=EDIT_WINDOW_DAYS):
    return 0 <= (today - class_date).days <= window_days


# ---------- data layer (in-memory stand-in for the database) ----------
class Database:
    def __init__(self):
        self.course_teacher = {}   # course_id -> teacher_id
        self.enrolled = {}         # course_id -> set of student ids
        self.attendance = {}       # (course_id, student_id, date) -> "P" or "A"
        self.assessments = {}      # assessment_id -> (course_id, max_marks)
        self.marks = {}            # (assessment_id, student_id) -> marks


class AccessDenied(Exception):
    pass


# ---------- service layer ----------
class AttendanceService:
    def __init__(self, db, today):
        self.db, self.today = db, today

    def mark(self, teacher_id, course_id, class_date, entries):
        if self.db.course_teacher.get(course_id) != teacher_id:
            raise AccessDenied("teacher is not assigned to this course")
        if not can_edit_attendance(class_date, self.today):
            raise ValueError("outside the 7-day edit window")
        for student_id, status in entries.items():
            if student_id not in self.db.enrolled.get(course_id, set()):
                raise ValueError("student is not enrolled")
            self.db.attendance[(course_id, student_id, class_date)] = status

    def summary(self, course_id, student_id):
        held = len({d for (c, s, d) in self.db.attendance if c == course_id})
        attended = sum(1 for (c, s, d), v in self.db.attendance.items()
                       if c == course_id and s == student_id and v == "P")
        pct = attendance_percentage(attended, held)
        return {"attended": attended, "held": held, "percentage": pct,
                "defaulter": is_defaulter(pct)}

    def defaulters(self, course_id):
        return sorted(s for s in self.db.enrolled.get(course_id, set())
                      if self.summary(course_id, s)["defaulter"])


class MarksService:
    def __init__(self, db):
        self.db = db

    def enter(self, teacher_id, assessment_id, student_id, marks):
        course_id, max_marks = self.db.assessments[assessment_id]
        if self.db.course_teacher.get(course_id) != teacher_id:
            raise AccessDenied("teacher is not assigned to this course")
        if student_id not in self.db.enrolled.get(course_id, set()):
            raise ValueError("student is not enrolled")
        self.db.marks[(assessment_id, student_id)] = validate_marks(marks, max_marks)

    def total_percentage(self, course_id, student_id):
        got = out_of = 0
        for a, (c, mx) in self.db.assessments.items():
            if c == course_id and (a, student_id) in self.db.marks:
                got += self.db.marks[(a, student_id)]
                out_of += mx
        return round(got / out_of * 100, 2) if out_of else 0.0
