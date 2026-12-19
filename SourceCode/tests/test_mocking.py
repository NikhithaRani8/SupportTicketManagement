"""MagicMock tests: the ticket service dependency is replaced (section 12.2)."""
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

import cache
from auth import get_current_user
from crud import get_ticket_service
from main import app

SAMPLE = SimpleNamespace(id=1, title="Email issue", description="Access error",
                         category="Technical", priority="Medium", status="Open",
                         user_id=1, created_at=datetime(2026, 12, 16),
                         updated_at=datetime(2026, 12, 16))


@pytest.fixture
def mocked():
    service = MagicMock()
    fake_user = SimpleNamespace(id=1, name="Asha", role="user", is_active=True)
    app.dependency_overrides[get_ticket_service] = lambda: service
    app.dependency_overrides[get_current_user] = lambda: fake_user
    cache.clear()
    yield TestClient(app), service
    app.dependency_overrides.clear()
    cache.clear()


def test_mock_get_success(mocked):
    client, service = mocked
    service.get.return_value = SAMPLE
    response = client.get("/tickets/1")
    assert response.status_code == 200
    assert response.json()["title"] == "Email issue"
    service.get.assert_called_once_with(1)


def test_mock_get_not_found(mocked):
    client, service = mocked
    service.get.return_value = None
    response = client.get("/tickets/99")
    assert response.status_code == 404
    assert response.json() == {"detail": "Ticket not found"}


def test_mock_post_success(mocked):
    client, service = mocked
    service.create.return_value = SAMPLE
    payload = {"title": "Email issue", "description": "Access error",
               "category": "Technical", "priority": "Medium"}
    response = client.post("/tickets", json=payload)
    assert response.status_code == 201
    assert response.json()["id"] == 1
    service.create.assert_called_once_with(1, payload)


@pytest.mark.parametrize("error,message", [
    (SQLAlchemyError("secret detail"), "Database operation failed"),
    (RuntimeError("secret detail"), "Unexpected application exception"),
])
def test_mock_exception(mocked, caplog, error, message):
    client, service = mocked
    service.get.side_effect = error
    response = client.get("/tickets/1")
    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected error occurred"}
    assert "secret detail" not in response.text
    assert any(r.levelname == "ERROR" and message in r.getMessage() for r in caplog.records)
