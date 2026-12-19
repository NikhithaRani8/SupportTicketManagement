"""Controlled one-time administrator setup: python create_admin.py"""
import os

import crud
from auth import hash_password
from database import Base, SessionLocal, engine
from logging_config import logger

email, password = os.getenv("ADMIN_EMAIL"), os.getenv("ADMIN_PASSWORD")
if not email or not password or len(password) < 8:
    raise SystemExit("Set ADMIN_EMAIL and ADMIN_PASSWORD (8+ characters) in .env")

Base.metadata.create_all(bind=engine)
db = SessionLocal()
if crud.get_user_by_email(db, email):
    print("Account already exists:", email)
else:
    crud.create_user(db, "Administrator", email, hash_password(password), role="admin")
    logger.info("Administrator account created")
db.close()
