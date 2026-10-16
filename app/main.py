from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api import academics, auth, profiles, relationships, staff, students
from database import engine

app = FastAPI(title="Preschool Connect API", version="1.0.0")
for route in (auth.router, profiles.router, staff.router, students.router, relationships.router, academics.router):
    app.include_router(route, prefix="/api/v1")


@app.get("/health", tags=["health"])
def health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Database unavailable") from exc
    return {"status": "ok", "database": "connected"}


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "frontend", html=True), name="frontend")
