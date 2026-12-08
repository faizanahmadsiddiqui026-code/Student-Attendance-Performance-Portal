"""Test setup: a throw-away SQLite database, so no MySQL server is needed to run the tests."""
import os
import tempfile

_db_file = os.path.join(tempfile.gettempdir(), "sapp_test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db_file}"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.database import Base, SessionLocal, engine  # noqa: E402
from backend.main import app  # noqa: E402
from backend.models import Course, Enrollment, User  # noqa: E402
from backend.security import hash_password  # noqa: E402


@pytest.fixture()
def db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    session.add(User(username="admin", name="Admin", role="admin", password_hash=hash_password("admin123")))
    t1 = User(username="t1", name="Teacher One", role="teacher", password_hash=hash_password("teacher123"))
    t2 = User(username="t2", name="Teacher Two", role="teacher", password_hash=hash_password("teacher123"))
    session.add_all([t1, t2])
    students = [User(username=f"s{i}", name=f"Student {i}", role="student", roll_no=f"R{i}", semester=5,
                     password_hash=hash_password("student123")) for i in (1, 2, 3)]
    session.add_all(students)
    session.flush()
    c1 = Course(code="C1", name="Course One", teacher_id=t1.id, semester=5)
    c2 = Course(code="C2", name="Course Two", teacher_id=t2.id, semester=5)
    c3 = Course(code="C3", name="Empty Course", teacher_id=t1.id, semester=5)   # no students (AT-07)
    session.add_all([c1, c2, c3])
    session.flush()
    for s in students:
        session.add(Enrollment(student_id=s.id, course_id=c1.id))
    session.commit()
    yield session
    session.close()


@pytest.fixture()
def client(db):
    return TestClient(app)


@pytest.fixture()
def login(client):
    def _login(username, password):
        r = client.post("/api/auth/login", json={"username": username, "password": password})
        assert r.status_code == 200, r.text
        return {"Authorization": "Bearer " + r.json()["token"]}
    return _login


@pytest.fixture()
def ids(db):
    """Handy lookups: ids['s1'], ids['C1'] ..."""
    out = {u.username: u.id for u in db.query(User).all()}
    out.update({c.code: c.id for c in db.query(Course).all()})
    return out
