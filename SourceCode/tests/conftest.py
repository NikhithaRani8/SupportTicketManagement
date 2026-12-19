"""Isolated in-memory database and separate log file for tests."""
import os
from pathlib import Path

os.environ["SECRET_KEY"] = "test-only-secret"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["LOG_FILE"] = str(Path(__file__).parent.parent / "logs" / "test.log")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import cache
import crud
from auth import hash_password
from database import Base, get_db
from main import app

PASSWORD = "Support@123"


@pytest.fixture
def make_client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False)

    def test_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = test_db
    cache.clear()

    def factory(email=None, role="user"):
        client = TestClient(app)
        if email:
            db = Session()
            crud.create_user(db, "Test", email, hash_password(PASSWORD), role)
            db.close()
            response = client.post("/login", json={"email": email, "password": PASSWORD})
            assert response.status_code == 200
        return client

    yield factory
    app.dependency_overrides.clear()
    cache.clear()
