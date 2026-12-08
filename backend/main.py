"""SAPP application entry point.

Run from the project root:   uvicorn backend.main:app --reload
Open:                        http://127.0.0.1:8000
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .database import Base, engine
from .routers import admin, auth, reports, student, teacher

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(title="Student Attendance & Performance Portal (SAPP)", version="1.0")

Base.metadata.create_all(bind=engine)  # creates the tables if they do not exist

for r in (auth, admin, teacher, student, reports):
    app.include_router(r.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


app.mount("/static", StaticFiles(directory=FRONTEND), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(FRONTEND / "index.html")
