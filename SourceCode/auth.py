"""Password hashing and session-based authentication / authorization."""
from fastapi import Depends, HTTPException, Request
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from database import get_db
from models import User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
FORBIDDEN = "You do not have permission to access this resource"


def hash_password(password):
    return pwd_context.hash(password)


def verify_password(password, hashed):
    return pwd_context.verify(password, hashed)


def get_current_user(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    user = db.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise HTTPException(401, "Authentication required")
    return user


def require_user(current=Depends(get_current_user)):
    if current.role != "user":
        raise HTTPException(403, FORBIDDEN)
    return current


def require_admin(current=Depends(get_current_user)):
    if current.role != "admin":
        raise HTTPException(403, FORBIDDEN)
    return current
