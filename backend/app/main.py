from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.app.api import academics, attendance, auth, features, missions, profiles, rewards, staff, students
from backend.database.database import engine

app = FastAPI(title="Preschool Connect API", version="2.0.0")
HOME_PAGE = Path(__file__).resolve().parents[2] / "frontend" / "HomePage" / "index.html"
LOGIN_PAGE = Path(__file__).resolve().parents[2] / "frontend" / "HomePage" / "signin.html"
PORTAL_PAGE = Path(__file__).resolve().parents[2] / "frontend" / "HomePage" / "portal.html"
REGISTER_PAGE = Path(__file__).resolve().parents[2] / "frontend" / "HomePage" / "register.html"


@app.middleware("http")
async def prevent_frontend_cache(request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.endswith((".html", ".js")):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    return response


for route in (auth.router, profiles.router, staff.router, students.router, academics.router, attendance.router, features.router, rewards.router, missions.router):
    app.include_router(route, prefix="/api/v1")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(HOME_PAGE, media_type="text/html", headers={"Cache-Control": "no-store, no-cache, must-revalidate"})


@app.get("/portal.html", include_in_schema=False)
def portal_select():
    return FileResponse(PORTAL_PAGE, media_type="text/html", headers={"Cache-Control": "no-store, no-cache, must-revalidate"})


@app.get("/signin", include_in_schema=False)
def signin():
    return FileResponse(LOGIN_PAGE, media_type="text/html", headers={"Cache-Control": "no-store, no-cache, must-revalidate"})


@app.get("/register", include_in_schema=False)
def register():
    return FileResponse(REGISTER_PAGE, media_type="text/html", headers={"Cache-Control": "no-store, no-cache, must-revalidate"})


@app.get("/health", tags=["health"])
def health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Database unavailable") from exc
    return {"status": "ok", "database": "connected"}


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[2] / "frontend", html=True), name="frontend")
