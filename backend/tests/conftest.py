"""Tests run against a real PostgreSQL database named by TEST_DATABASE_URL.

createdb nirikshak_test
TEST_DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/nirikshak_test pytest
"""

import os

TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://nirikshak:nirikshak@localhost:5432/nirikshak_test")
os.environ["DATABASE_URL"] = TEST_DB
os.environ["ENVIRONMENT"] = "development"
os.environ.pop("OWNER_EMAIL", None)
os.environ.pop("OWNER_PASSWORD", None)

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.bootstrap import create_owner  # noqa: E402

OWNER_EMAIL = "owner@nirikshak.example.com"
OWNER_PASSWORD = "OwnerPass123"


@pytest.fixture(scope="session", autouse=True)
async def _schema():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


@pytest.fixture(autouse=True)
async def _clean():
    yield
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
async def db():
    async with SessionLocal() as session:
        yield session


def make_client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.fixture
async def anon():
    async with make_client() as client:
        yield client


@pytest.fixture
async def owner(db):
    await create_owner(db, OWNER_EMAIL, OWNER_PASSWORD, "Test Owner")
    async with make_client() as client:
        r = await client.post("/api/auth/login", json={"username": OWNER_EMAIL, "password": OWNER_PASSWORD})
        assert r.status_code == 200, r.text
        yield client


async def login_as(username: str, temp_password: str, new_password: str = "NewPass12345") -> AsyncClient:
    """Log in with a temporary password and replace it, returning a ready client."""
    client = make_client()
    r = await client.post("/api/auth/login", json={"username": username, "password": temp_password})
    assert r.status_code == 200, r.text
    r = await client.post(
        "/api/auth/change-password", json={"current_password": temp_password, "new_password": new_password}
    )
    assert r.status_code == 200, r.text
    return client


@pytest.fixture
async def world(owner):
    """CDAC Mumbai with two courses, modules, a batch each, and one person in every role."""
    centre = (await owner.post("/api/centres", json={"code": "MUM", "name": "CDAC Mumbai", "city": "Mumbai"})).json()
    other_centre = (await owner.post("/api/centres", json={"code": "PUN", "name": "CDAC Pune"})).json()
    ac = (await owner.post("/api/courses", json={"code": "PGCP-AC", "name": "Advanced Computing"})).json()
    bda = (await owner.post("/api/courses", json={"code": "PGCP-BDA", "name": "Big Data Analytics"})).json()
    for i, (code, name) in enumerate([("JAVA", "Java"), ("DBMS", "Database Technologies")], start=1):
        r = await owner.post(f"/api/courses/{ac['id']}/modules", json={"code": code, "name": name, "sequence": i})
        assert r.status_code == 201, r.text
    await owner.post(f"/api/courses/{bda['id']}/modules", json={"code": "SPARK", "name": "Spark"})

    ac_batch = (
        await owner.post(
            "/api/batches",
            json={
                "centre_id": centre["id"],
                "course_id": ac["id"],
                "name": "Feb 2026",
                "mode": "online",
                "start_date": "2026-02-01",
            },
        )
    ).json()
    bda_batch = (
        await owner.post(
            "/api/batches",
            json={
                "centre_id": centre["id"],
                "course_id": bda["id"],
                "name": "Feb 2026",
                "mode": "offline",
                "start_date": "2026-02-01",
            },
        )
    ).json()

    async def staff(email: str, role: str, **scope) -> tuple[dict, AsyncClient]:
        r = await owner.post(
            "/api/users", json={"email": email, "full_name": email.split("@")[0], "role": role, **scope}
        )
        assert r.status_code == 201, r.text
        body = r.json()
        return body["user"], await login_as(email, body["temporary_password"])

    director, director_c = await staff("director@cdac.example.com", "director", centre_id=centre["id"])
    lead, lead_c = await staff("lead.ac@cdac.example.com", "module_lead", centre_id=centre["id"], course_id=ac["id"])
    faculty, faculty_c = await staff("faculty@cdac.example.com", "faculty", centre_id=centre["id"])
    other_faculty, other_faculty_c = await staff("faculty2@cdac.example.com", "faculty", centre_id=centre["id"])

    java = next(o for o in ac_batch["offerings"] if o["module_code"] == "JAVA")
    r = await owner.put(f"/api/offerings/{java['id']}/faculty", json={"user_ids": [faculty["id"]]})
    assert r.status_code == 200, r.text

    r = await owner.post(
        f"/api/batches/{ac_batch['id']}/students",
        json={"prn": "250001", "full_name": "Asha Student", "email": "asha@student.example.com"},
    )
    assert r.status_code == 201, r.text
    student_c = await login_as("250001", r.json()["temporary_password"])

    clients = [director_c, lead_c, faculty_c, other_faculty_c, student_c]
    yield {
        "centre": centre,
        "other_centre": other_centre,
        "ac": ac,
        "bda": bda,
        "ac_batch": ac_batch,
        "bda_batch": bda_batch,
        "java": java,
        "director": director_c,
        "lead": lead_c,
        "lead_user": lead,
        "faculty": faculty_c,
        "faculty_user": faculty,
        "other_faculty": other_faculty_c,
        "student": student_c,
    }
    for c in clients:
        await c.aclose()
