"""Controlled failures for scenarios E01-E04 and E06. Demo only.

Run: uvicorn failure_demo:app   (the real database is not damaged)
"""
from sqlalchemy.exc import OperationalError

from crud import TicketService, get_ticket_service
from database import SessionLocal, get_db
from main import app


def db_failure(*args):
    raise OperationalError("simulated", {}, Exception("simulated database failure"))


def unexpected_failure(*args):
    raise RuntimeError("simulated unexpected failure")


class FailingService(TicketService):
    create = db_failure                # E01
    list_for_user = db_failure         # E02
    update = unexpected_failure        # E03
    delete = unexpected_failure        # E04


def failing_service():
    db = SessionLocal()
    try:
        yield FailingService(db)
    finally:
        db.close()


def failing_session():
    db = SessionLocal()
    db.commit = db_failure             # E06: try POST /register
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_ticket_service] = failing_service
app.dependency_overrides[get_db] = failing_session
