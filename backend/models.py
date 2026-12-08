"""ORM models: tables D1 Users, D2 Courses & Enrollments, D3 Attendance, D4 Marks."""
from sqlalchemy import (Boolean, Column, Date, Float, ForeignKey, Integer, String,
                        UniqueConstraint)
from sqlalchemy.orm import relationship

from .database import Base


class User(Base):  # D1
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(120), nullable=True)
    password_hash = Column(String(100), nullable=False)
    role = Column(String(10), nullable=False)  # student / teacher / admin
    active = Column(Boolean, nullable=False, default=True)
    roll_no = Column(String(30), nullable=True)       # students
    semester = Column(Integer, nullable=True)         # students
    employee_id = Column(String(30), nullable=True)   # teachers
    department = Column(String(60), nullable=True)    # teachers


class Course(Base):  # D2
    __tablename__ = "courses"
    id = Column(Integer, primary_key=True)
    code = Column(String(20), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    credits = Column(Integer, nullable=False, default=3)
    semester = Column(Integer, nullable=True)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    active = Column(Boolean, nullable=False, default=True)

    teacher = relationship("User")


class Enrollment(Base):  # D2
    __tablename__ = "enrollments"
    id = Column(Integer, primary_key=True)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    __table_args__ = (UniqueConstraint("student_id", "course_id", name="uq_enrollment"),)

    student = relationship("User")
    course = relationship("Course")


class AttendanceRecord(Base):  # D3
    __tablename__ = "attendance"
    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    class_date = Column(Date, nullable=False)
    status = Column(String(1), nullable=False)  # P or A
    # FR-8: one row per student, course and date
    __table_args__ = (UniqueConstraint("course_id", "student_id", "class_date",
                                       name="uq_attendance"),)


class Assessment(Base):  # D4
    __tablename__ = "assessments"
    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    name = Column(String(80), nullable=False)
    type = Column(String(20), nullable=False)  # quiz / mid-term / assignment / end-term
    max_marks = Column(Float, nullable=False)
    weightage = Column(Float, nullable=False, default=0.0)


class MarkRecord(Base):  # D4
    __tablename__ = "marks"
    id = Column(Integer, primary_key=True)
    assessment_id = Column(Integer, ForeignKey("assessments.id"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    marks = Column(Float, nullable=False)
    __table_args__ = (UniqueConstraint("assessment_id", "student_id", name="uq_mark"),)
