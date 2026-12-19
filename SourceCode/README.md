# Online Support Ticket Management System

A FastAPI REST API where users raise and track support tickets and an administrator manages them.

**Technologies:** FastAPI, SQLite, SQLAlchemy, Pydantic v2, Starlette SessionMiddleware, passlib (bcrypt), logging, in-memory cache, Pytest, MagicMock. Python 3.8.10.

## Structure
| File | Responsibility |
|---|---|
| main.py | App, endpoints, exception handlers |
| database.py / models.py | Engine, session, two tables |
| schemas.py | Request and response models |
| auth.py | Hashing, session checks, roles |
| crud.py | Database operations |
| cache.py | Per-user ticket cache (60 s) |
| logging_config.py | logs/application.log |
| create_admin.py | Administrator setup |
| failure_demo.py | Controlled failures for evidence |
| tests/ | API and MagicMock tests |

**Relationship:** one user has many tickets (`support_tickets.user_id` -> `users.id`).

## Setup
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env        # then edit SECRET_KEY, ADMIN_EMAIL, ADMIN_PASSWORD
    python create_admin.py
    uvicorn main:app --reload

Swagger UI: http://127.0.0.1:8000/docs

- **Users** register with `POST /register` (always role `user`).
- **Administrator** is created only by `create_admin.py`.
- **Tests:** `pytest -v`

## Features
- Registration, login, logout with cookie sessions; hashed passwords
- Role-based access: 401 when not logged in, 403 when not permitted
- Ticket create, list, view, PUT, PATCH, delete with ownership checks
- User and administrator dashboards, user and ticket listings
- Per-user cache with expiry, cleared on create, update and delete
- INFO / WARNING / ERROR logging without passwords or secrets

## Design choices
- Another user's ticket returns **403**; a missing ticket returns **404**.
- Only normal users create tickets. Owners and administrators can view, update and delete.
- Timestamps are stored in UTC.

## Failure demonstration
Stop the app and run `uvicorn failure_demo:app`. Log in as a user, then: E01 `POST /tickets`, E02 `GET /tickets`, E03 `PATCH /tickets/{id}`, E04 `DELETE /tickets/{id}`, E06 `POST /register`. E05 is `test_mock_exception`. E03/E04 need an existing ticket of that user.
