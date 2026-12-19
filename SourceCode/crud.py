"""All database operations."""
from fastapi import Depends
from sqlalchemy.orm import Session

from database import get_db
from models import SupportTicket, User


def get_user_by_email(db, email):
    return db.query(User).filter(User.email == email.lower()).first()


def create_user(db, name, email, password_hash, role="user"):
    user = User(name=name, email=email.lower(), password=password_hash, role=role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


class TicketService:
    """Ticket operations behind one dependency, so tests can replace it."""

    def __init__(self, db):
        self.db = db

    def list_for_user(self, user_id):
        return (self.db.query(SupportTicket).filter(SupportTicket.user_id == user_id)
                .order_by(SupportTicket.id.desc()).all())

    def list_all(self):
        return self.db.query(SupportTicket).order_by(SupportTicket.id).all()

    def get(self, ticket_id):
        return self.db.get(SupportTicket, ticket_id)

    def create(self, user_id, data):
        ticket = SupportTicket(user_id=user_id, **data)
        self.db.add(ticket)
        self.db.commit()
        self.db.refresh(ticket)
        return ticket

    def update(self, ticket, data):
        for field, value in data.items():
            setattr(ticket, field, value)
        self.db.commit()
        self.db.refresh(ticket)
        return ticket

    def delete(self, ticket):
        self.db.delete(ticket)
        self.db.commit()


def get_ticket_service(db: Session = Depends(get_db)):
    return TicketService(db)
