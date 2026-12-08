"""Request bodies (Pydantic). Input validation lives here and in services."""
from datetime import date
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class ChangePasswordIn(BaseModel):
    old_password: str
    new_password: str = Field(min_length=6)


class UserIn(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    name: str = Field(min_length=1, max_length=100)
    email: Optional[str] = None
    password: str = Field(min_length=6)
    role: str = Field(pattern="^(student|teacher|admin)$")
    roll_no: Optional[str] = None
    semester: Optional[int] = None
    employee_id: Optional[str] = None
    department: Optional[str] = None


class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    password: Optional[str] = Field(default=None, min_length=6)
    active: Optional[bool] = None
    roll_no: Optional[str] = None
    semester: Optional[int] = None
    employee_id: Optional[str] = None
    department: Optional[str] = None


class CourseIn(BaseModel):
    code: str = Field(min_length=2, max_length=20)
    name: str = Field(min_length=1, max_length=100)
    credits: int = Field(default=3, ge=1, le=10)
    semester: Optional[int] = None
    teacher_id: Optional[int] = None


class CourseUpdate(BaseModel):
    name: Optional[str] = None
    credits: Optional[int] = Field(default=None, ge=1, le=10)
    semester: Optional[int] = None
    teacher_id: Optional[int] = None
    active: Optional[bool] = None


class EnrollIn(BaseModel):
    student_ids: List[int]


class AttendanceIn(BaseModel):
    class_date: date
    # student_id -> "P" or "A"
    entries: Dict[int, str]


class AssessmentIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    type: str = Field(pattern="^(quiz|mid-term|assignment|end-term)$")
    max_marks: float = Field(gt=0)
    weightage: float = Field(default=0, ge=0, le=100)


class MarksIn(BaseModel):
    # student_id -> marks (kept loose so the validator in sapp.py rejects bad values)
    entries: Dict[int, object]
