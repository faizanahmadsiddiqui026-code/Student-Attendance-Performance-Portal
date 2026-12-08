<<<<<<< HEAD
# SAPP - Student Attendance & Performance Portal

Mini project for Software Engineering Lab (Experiment 14) - Faizan Ahmad Siddiqui.

A web portal where **admins** manage users and courses, **teachers** mark attendance and enter marks,
and **students** see their own attendance, marks, grade and low-attendance alerts.

- Backend: Python, FastAPI, SQLAlchemy
- Database: MySQL (SQLite is used only by the automated tests)
- Frontend: plain HTML, CSS and JavaScript (served by FastAPI, no build step)
- Business rules (`sapp.py`) are the ones unit-tested in Experiment 10 and are reused by the API.

## Folder structure

```
sapp.py, test_sapp.py, metrics.py   Experiments 10-12 (rules, unit tests, metrics script)
backend/
  main.py        app entry point
  config.py      settings (.env)
  database.py    MySQL connection
  models.py      tables: users, courses, enrollments, attendance, assessments, marks
  security.py    bcrypt passwords, JWT sessions (15 minute timeout)
  deps.py        login check and role check
  schemas.py     request validation
  services.py    business logic (uses sapp.py)
  routers/       auth, admin, teacher, student, reports
frontend/        index.html, style.css, app.js
tests/           API and system tests (test names carry the Experiment 9 test-case IDs)
seed.py          demo data
schema.sql       MySQL tables (optional - the app creates them itself)
```

## Run it

1. Install Python 3.10+ and MySQL 8.
2. Create the database: `mysql -u root -p -e "CREATE DATABASE sapp CHARACTER SET utf8mb4;"`
3. Install packages:
   ```
   python -m venv .venv
   .venv\Scripts\activate          (Windows)      source .venv/bin/activate   (Linux/Mac)
   pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env` and put your MySQL password in `DATABASE_URL`.
5. Add demo data: `python seed.py`
6. Start the server: `uvicorn backend.main:app --reload`
7. Open http://127.0.0.1:8000  (API documentation: http://127.0.0.1:8000/docs)

## Demo logins

| Role    | Username               | Password   |
|---------|------------------------|------------|
| Admin   | admin                  | admin123   |
| Teacher | teacher1, teacher2     | teacher123 |
| Student | student1 ... student12 | student123 |

## Tests

```
python -m unittest test_sapp -v      # 28 unit/integration tests from Experiment 10
python -m pytest tests -v            # 42 API/system tests (uses SQLite, no MySQL needed)
python metrics.py sapp.py            # size, cyclomatic complexity, Halstead
```

## Requirements covered

| Requirement | Where |
|---|---|
| FR-1, FR-2 login, logout | `routers/auth.py` |
| FR-3, FR-4 users, courses, enrollment | `routers/admin.py` |
| FR-5 change password | `routers/auth.py` |
| FR-6 to FR-8 mark / edit attendance, no duplicates | `services.mark_attendance` |
| FR-9, FR-10 percentage and defaulter flag | `services.attendance_summary` |
| FR-11 to FR-14 assessments, marks, total, grade bands | `services.enter_marks`, `marks_summary`, `grade_for` |
| FR-15 student sees only own data | `routers/student.py` |
| FR-16 teacher sees only own courses | `routers/teacher.py` |
| FR-17 reports | `routers/reports.py` |
| FR-18 PDF / CSV export | `routers/reports.py` |
| FR-19 low-attendance alert | `services.student_alerts` |
| BR-1 75% rule, BR-2 teacher owns course, BR-3 marks limit, BR-4 7-day edit window, BR-5 active course | `sapp.py`, `services.py` |
=======
# Student-Attendance-Performance-Portal
Software Engineering Lab Project
>>>>>>> e7bee15cf6cedc77526af00244fcdcd2894c4857
