"""
Тесты работают на SQLite в памяти — PostgreSQL и Redis для них не нужны.
"""
import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["REDIS_URL"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402,F401
from app.core.cache import cache  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSession = sessionmaker(bind=engine, autoflush=False)


def override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client():
    Base.metadata.create_all(engine)
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    cache.clear()


@pytest.fixture
def db():
    session = TestingSession()
    yield session
    session.close()


def register_and_login(client, email, role="customer", password="password123"):
    client.post("/api/auth/register", json={
        "full_name": "Test User", "email": email, "password": password, "role": role,
    })
    tokens = client.post("/api/auth/login", json={"email": email, "password": password}).json()
    return {"Authorization": f"Bearer {tokens['access_token']}"}, tokens


@pytest.fixture
def customer(client):
    headers, _ = register_and_login(client, "guest@test.com")
    return headers


@pytest.fixture
def owner(client):
    headers, _ = register_and_login(client, "owner@test.com", role="hotel_owner")
    return headers


@pytest.fixture
def admin(client, db):
    register_and_login(client, "admin@test.com")
    user = db.query(User).filter(User.email == "admin@test.com").one()
    user.role = "admin"
    db.commit()
    headers, _ = register_and_login(client, "admin@test.com")
    return headers


@pytest.fixture
def hotel_with_room(client, owner):
    hotel = client.post("/api/hotels", headers=owner, json={
        "name": "Test Hotel", "city": "Ташкент", "address": "ул. 1", "stars": 4,
    }).json()
    room = client.post(f"/api/hotels/{hotel['id']}/rooms", headers=owner, json={
        "name": "Стандарт", "room_type": "double", "price_per_night": 100, "capacity": 2,
    }).json()
    return hotel, room
