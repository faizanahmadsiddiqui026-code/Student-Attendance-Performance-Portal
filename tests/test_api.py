"""API and system tests. Test names carry the Experiment 9 test-case IDs they automate."""
from datetime import date, timedelta

import jwt

from backend import config
from backend.security import create_token

TODAY = date.today().isoformat()


def days_ago(n):
    return (date.today() - timedelta(days=n)).isoformat()


def mark(client, headers, course_id, class_date, statuses):
    return client.post(f"/api/teacher/courses/{course_id}/attendance", headers=headers,
                       json={"class_date": class_date, "entries": statuses})


# ===================== Login and session (LG-01 to LG-06, FR-1, FR-2, FR-3, FR-5) =====================
def test_LG_01_valid_login(client):
    r = client.post("/api/auth/login", json={"username": "t1", "password": "teacher123"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "teacher"


def test_LG_02_wrong_password(client):
    r = client.post("/api/auth/login", json={"username": "t1", "password": "wrong"})
    assert r.status_code == 401 and "Invalid credentials" in r.json()["detail"]


def test_LG_03_empty_fields(client):
    assert client.post("/api/auth/login", json={"username": "", "password": ""}).status_code == 422


def test_LG_04_deactivated_user(client, login, ids):
    admin = login("admin", "admin123")
    assert client.delete(f"/api/admin/users/{ids['s1']}", headers=admin).status_code == 200
    r = client.post("/api/auth/login", json={"username": "s1", "password": "student123"})
    assert r.status_code == 403 and "inactive" in r.json()["detail"]


def test_LG_05_session_timeout(client, ids):
    import datetime as dt
    expired = jwt.encode({"sub": str(ids["t1"]), "role": "teacher", "jti": "x",
                          "exp": dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1)},
                         config.SECRET_KEY, algorithm=config.ALGORITHM)
    r = client.get("/api/auth/me", headers={"Authorization": "Bearer " + expired})
    assert r.status_code == 401
    assert config.SESSION_TIMEOUT_MINUTES == 15


def test_LG_06_logout_destroys_session(client, login):
    headers = login("t1", "teacher123")
    assert client.get("/api/auth/me", headers=headers).status_code == 200
    client.post("/api/auth/logout", headers=headers)
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_no_token_rejected(client):
    assert client.get("/api/teacher/courses").status_code == 401


def test_roles_cannot_cross(client, login):
    student = login("s1", "student123")
    assert client.get("/api/admin/users", headers=student).status_code == 403
    assert client.get("/api/teacher/courses", headers=student).status_code == 403


def test_FR_5_change_password(client, login):
    headers = login("s1", "student123")
    r = client.post("/api/auth/change-password", headers=headers,
                    json={"old_password": "student123", "new_password": "newpass99"})
    assert r.status_code == 200
    assert client.post("/api/auth/login", json={"username": "s1", "password": "student123"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "s1", "password": "newpass99"}).status_code == 200


def test_FR_5_wrong_old_password(client, login):
    headers = login("s1", "student123")
    r = client.post("/api/auth/change-password", headers=headers,
                    json={"old_password": "nope", "new_password": "newpass99"})
    assert r.status_code == 400


def test_passwords_are_hashed(db):
    from backend.models import User
    assert all(u.password_hash.startswith("$2") for u in db.query(User).all())   # NFR-4 (bcrypt)


# ===================== Attendance (AT-01 to AT-07, FR-4, FR-6 to FR-8) =====================
def test_AT_01_mark_attendance(client, login, ids):
    t = login("t1", "teacher123")
    r = mark(client, t, ids["C1"], TODAY, {ids["s1"]: "P", ids["s2"]: "P", ids["s3"]: "A"})
    assert r.status_code == 200 and r.json()["saved"] == 3


def test_AT_02_duplicate_submission_updates(client, login, ids, db):
    from backend.models import AttendanceRecord
    t = login("t1", "teacher123")
    mark(client, t, ids["C1"], TODAY, {ids["s1"]: "A"})
    mark(client, t, ids["C1"], TODAY, {ids["s1"]: "P"})
    rows = db.query(AttendanceRecord).filter_by(student_id=ids["s1"]).all()
    assert len(rows) == 1 and rows[0].status == "P"


def test_AT_03_teacher_not_assigned(client, login, ids):
    other = login("t2", "teacher123")
    assert mark(client, other, ids["C1"], TODAY, {ids["s1"]: "P"}).status_code == 403
    assert client.get(f"/api/teacher/courses/{ids['C1']}/attendance?class_date={TODAY}",
                      headers=other).status_code == 403


def test_AT_04_edit_seven_days_old_allowed(client, login, ids):
    t = login("t1", "teacher123")
    assert mark(client, t, ids["C1"], days_ago(7), {ids["s1"]: "P"}).status_code == 200


def test_AT_05_edit_eight_days_old_rejected(client, login, ids):
    t = login("t1", "teacher123")
    r = mark(client, t, ids["C1"], days_ago(8), {ids["s1"]: "P"})
    assert r.status_code == 400 and "7 days" in r.json()["detail"]


def test_AT_06_missing_course_or_date(client, login, ids):
    t = login("t1", "teacher123")
    r = client.post(f"/api/teacher/courses/{ids['C1']}/attendance", headers=t, json={"entries": {}})
    assert r.status_code == 422                      # date missing
    assert mark(client, t, ids["C1"], TODAY, {}).status_code == 400   # nothing sent
    assert client.post("/api/teacher/courses/9999/attendance", headers=t,
                       json={"class_date": TODAY, "entries": {"1": "P"}}).status_code == 404


def test_AT_07_course_with_no_students(client, login, ids):
    t = login("t1", "teacher123")
    r = client.get(f"/api/teacher/courses/{ids['C3']}/attendance?class_date={TODAY}", headers=t)
    assert r.status_code == 200 and r.json()["students"] == []


def test_future_date_rejected(client, login, ids):
    t = login("t1", "teacher123")
    future = (date.today() + timedelta(days=1)).isoformat()
    assert mark(client, t, ids["C1"], future, {ids["s1"]: "P"}).status_code == 400


def test_invalid_status_and_not_enrolled(client, login, ids):
    t = login("t1", "teacher123")
    assert mark(client, t, ids["C1"], TODAY, {ids["s1"]: "X"}).status_code == 400
    assert mark(client, t, ids["C1"], TODAY, {ids["t2"]: "P"}).status_code == 400   # not a student of C1


def test_FR_4_assign_teacher_and_enroll(client, login, ids):
    admin = login("admin", "admin123")
    r = client.put(f"/api/admin/courses/{ids['C2']}", headers=admin, json={"teacher_id": ids["t1"]})
    assert r.status_code == 200 and r.json()["teacher_name"] == "Teacher One"
    r = client.post(f"/api/admin/courses/{ids['C2']}/students", headers=admin, json={"student_ids": [ids["s1"]]})
    assert r.json()["enrolled"] == 1
    t = login("t1", "teacher123")   # now assigned: sees C2
    assert ids["C2"] in [c["id"] for c in client.get("/api/teacher/courses", headers=t).json()]


def test_BR_5_enroll_only_in_active_course(client, login, ids):
    admin = login("admin", "admin123")
    client.put(f"/api/admin/courses/{ids['C2']}", headers=admin, json={"active": False})
    r = client.post(f"/api/admin/courses/{ids['C2']}/students", headers=admin, json={"student_ids": [ids["s1"]]})
    assert r.status_code == 400


# ===================== Percentage and defaulter flag through the API (CA-01, FR-9, FR-10, FR-19) =====================
def test_CA_defaulter_flag_and_alert(client, login, ids):
    t = login("t1", "teacher123")
    for i in range(4):   # 4 classes, s3 present only once
        mark(client, t, ids["C1"], days_ago(i), {ids["s1"]: "P", ids["s2"]: "P", ids["s3"]: "P" if i == 0 else "A"})
    s3 = login("s3", "student123")
    data = client.get("/api/student/me/overview", headers=s3).json()
    att = data["courses"][0]["attendance"]
    assert att == {"attended": 1, "held": 4, "percentage": 25.0, "defaulter": True}
    assert len(data["alerts"]) == 1 and "below 75%" in data["alerts"][0]        # FR-19
    s1 = login("s1", "student123")
    assert client.get("/api/student/me/overview", headers=s1).json()["alerts"] == []


def test_exactly_75_percent_is_not_defaulter(client, login, ids):
    t = login("t1", "teacher123")
    for i in range(4):   # s1 present 3 of 4 = 75%
        mark(client, t, ids["C1"], days_ago(i), {ids["s1"]: "A" if i == 0 else "P", ids["s2"]: "P", ids["s3"]: "P"})
    s1 = login("s1", "student123")
    att = client.get("/api/student/me/overview", headers=s1).json()["courses"][0]["attendance"]
    assert att["percentage"] == 75.0 and att["defaulter"] is False


# ===================== Marks (MK-01 to MK-08, FR-11 to FR-14) =====================
def new_assessment(client, t, course_id, max_marks=30, name="Mid-term", typ="mid-term"):
    r = client.post(f"/api/teacher/courses/{course_id}/assessments", headers=t,
                    json={"name": name, "type": typ, "max_marks": max_marks, "weightage": 30})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def put_marks(client, t, aid, entries):
    return client.post(f"/api/teacher/assessments/{aid}/marks", headers=t, json={"entries": entries})


def test_FR_11_create_assessment_linked_to_course(client, login, ids):
    t = login("t1", "teacher123")
    aid = new_assessment(client, t, ids["C1"])
    listing = client.get(f"/api/teacher/courses/{ids['C1']}/assessments", headers=t).json()
    assert [a["id"] for a in listing] == [aid]
    assert client.post(f"/api/teacher/courses/{ids['C1']}/assessments", headers=login("t2", "teacher123"),
                       json={"name": "x", "type": "quiz", "max_marks": 5}).status_code == 403


def test_MK_valid_boundary_and_invalid(client, login, ids):
    t = login("t1", "teacher123")
    aid = new_assessment(client, t, ids["C1"], 30)
    s1, s2, s3 = ids["s1"], ids["s2"], ids["s3"]
    assert put_marks(client, t, aid, {s1: 24}).status_code == 200            # MK-01
    assert put_marks(client, t, aid, {s1: 30}).status_code == 200            # MK-02
    assert put_marks(client, t, aid, {s1: 0}).status_code == 200             # MK-03
    r = put_marks(client, t, aid, {s2: 31})                                   # MK-04
    assert r.status_code == 400 and "exceed" in r.json()["detail"]
    assert put_marks(client, t, aid, {s2: -1}).status_code == 400            # MK-05
    assert put_marks(client, t, aid, {s2: "abc"}).status_code == 400         # MK-06
    sheet = client.get(f"/api/teacher/assessments/{aid}/marks", headers=t).json()
    assert {s["id"]: s["marks"] for s in sheet["students"]}[s2] is None      # invalid marks were not saved


def test_MK_07_teacher_not_assigned(client, login, ids):
    t = login("t1", "teacher123")
    aid = new_assessment(client, t, ids["C1"])
    assert put_marks(client, login("t2", "teacher123"), aid, {ids["s1"]: 20}).status_code == 403


def test_MK_08_update_recalculates_total_and_grade(client, login, ids):
    t = login("t1", "teacher123")
    aid = new_assessment(client, t, ids["C1"], 30)
    put_marks(client, t, aid, {ids["s1"]: 24})
    s1 = login("s1", "student123")
    mk = client.get("/api/student/me/overview", headers=s1).json()["courses"][0]["marks"]
    assert mk["percentage"] == 80.0 and mk["grade"] == "A"
    put_marks(client, t, aid, {ids["s1"]: 27})
    mk = client.get("/api/student/me/overview", headers=s1).json()["courses"][0]["marks"]
    assert mk["percentage"] == 90.0 and mk["grade"] == "A+"


def test_FR_14_grade_bands():
    from backend.services import grade_for
    assert [grade_for(p) for p in (95, 90, 89.99, 80, 70, 60, 50, 40, 39.99, 0)] == \
        ["A+", "A+", "A", "A", "B+", "B", "C", "D", "F", "F"]


def test_marks_not_enrolled_student_rejected(client, login, ids):
    t = login("t1", "teacher123")
    aid = new_assessment(client, t, ids["C1"])
    assert put_marks(client, t, aid, {ids["t2"]: 10}).status_code == 400


# ===================== Views and reports (VR-01 to VR-07, FR-15 to FR-18) =====================
def test_VR_01_student_views_own_data(client, login, ids):
    s1 = login("s1", "student123")
    data = client.get("/api/student/me/overview", headers=s1).json()
    assert [c["code"] for c in data["courses"]] == ["C1"]


def test_VR_02_student_cannot_open_another_student(client, login, ids):
    s1 = login("s1", "student123")
    assert client.get(f"/api/student/{ids['s2']}/overview", headers=s1).status_code == 403
    assert client.get(f"/api/student/{ids['s2']}/courses/{ids['C1']}/attendance", headers=s1).status_code == 403
    assert client.get(f"/api/student/{ids['s1']}/overview", headers=s1).status_code == 200


def test_VR_03_teacher_class_report(client, login, ids):
    t = login("t1", "teacher123")
    rows = client.get(f"/api/teacher/courses/{ids['C1']}/report", headers=t).json()["rows"]
    assert len(rows) == 3 and {"attendance_pct", "marks_pct", "defaulter"} <= set(rows[0])


def test_VR_04_teacher_cannot_open_other_course(client, login, ids):
    assert client.get(f"/api/teacher/courses/{ids['C1']}/report", headers=login("t2", "teacher123")).status_code == 403
    s_of_c1 = ids["s1"]
    assert client.get(f"/api/student/{s_of_c1}/overview", headers=login("t2", "teacher123")).status_code == 403


def test_VR_05_defaulter_list(client, login, ids):
    t = login("t1", "teacher123")
    for i in range(4):
        mark(client, t, ids["C1"], days_ago(i), {ids["s1"]: "P", ids["s2"]: "P", ids["s3"]: "P" if i == 0 else "A"})
    rows = client.get("/api/reports/defaulters", headers=login("admin", "admin123")).json()
    assert [r["roll_no"] for r in rows] == ["R3"]
    assert client.get("/api/reports/defaulters", headers=t).status_code == 403   # admin only


def test_VR_06_export_csv_matches_screen(client, login, ids):
    t = login("t1", "teacher123")
    mark(client, t, ids["C1"], TODAY, {ids["s1"]: "P", ids["s2"]: "A", ids["s3"]: "P"})
    screen = client.get(f"/api/teacher/courses/{ids['C1']}/report", headers=t).json()["rows"]
    r = client.get(f"/api/reports/export/{ids['C1']}?fmt=csv", headers=t)
    lines = r.text.strip().splitlines()
    assert r.headers["content-type"].startswith("text/csv")
    assert len(lines) == len(screen) + 1                       # header + one row per student
    assert lines[1].split(",")[1] == screen[0]["name"]


def test_VR_06_export_pdf(client, login, ids):
    r = client.get(f"/api/reports/export/{ids['C1']}?fmt=pdf", headers=login("admin", "admin123"))
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert client.get(f"/api/reports/export/{ids['C1']}?fmt=xml", headers=login("admin", "admin123")).status_code == 400
    assert client.get(f"/api/reports/export/{ids['C1']}?fmt=csv", headers=login("t2", "teacher123")).status_code == 403


def test_VR_07_report_with_no_data(client, login, ids):
    admin = login("admin", "admin123")
    assert client.get("/api/reports/defaulters", headers=admin).json() == []
    rows = client.get("/api/reports/course-wise", headers=admin).json()
    assert all(r["avg_attendance"] == 0 for r in rows)
    t = login("t1", "teacher123")
    assert client.get(f"/api/teacher/courses/{ids['C3']}/report", headers=t).json()["rows"] == []


def test_class_wise_report(client, login, ids):
    t = login("t1", "teacher123")
    mark(client, t, ids["C1"], TODAY, {ids["s1"]: "P", ids["s2"]: "P", ids["s3"]: "P"})
    rows = client.get("/api/reports/class-wise", headers=login("admin", "admin123")).json()
    assert rows[0]["semester"] == 5 and rows[0]["avg_attendance"] == 100.0


# ===================== Admin user management (FR-3) =====================
def test_FR_3_create_update_deactivate_user(client, login):
    admin = login("admin", "admin123")
    body = {"username": "newstu", "name": "New Student", "password": "secret12", "role": "student", "roll_no": "R9"}
    r = client.post("/api/admin/users", headers=admin, json=body)
    assert r.status_code == 201 and r.json()["active"] is True
    assert client.post("/api/admin/users", headers=admin, json=body).status_code == 400    # duplicate username
    uid = r.json()["id"]
    assert client.put(f"/api/admin/users/{uid}", headers=admin, json={"name": "Renamed"}).json()["name"] == "Renamed"
    assert client.delete(f"/api/admin/users/{uid}", headers=admin).json()["active"] is False


def test_admin_cannot_deactivate_self(client, login, ids):
    admin = login("admin", "admin123")
    assert client.delete(f"/api/admin/users/{ids['admin']}", headers=admin).status_code == 400


def test_NFR_security_inputs_validated(client, login):
    admin = login("admin", "admin123")
    bad = {"username": "ab", "name": "x", "password": "123", "role": "hacker"}
    assert client.post("/api/admin/users", headers=admin, json=bad).status_code == 422
