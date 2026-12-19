"""Online Support Ticket Management System."""
import os
from typing import List

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

import cache
import crud
import schemas
from auth import FORBIDDEN, get_current_user, hash_password, require_admin, require_user, verify_password
from crud import TicketService, get_ticket_service
from database import Base, engine, get_db
from logging_config import logger
from models import SupportTicket, User

load_dotenv()
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is not set. Copy .env.example to .env first.")

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Online Support Ticket Management System",
    version="1.0.0",
    description="Raise, track and manage support requests.\n\n"
                "**How to use:** register, then `POST /login`. The session cookie is sent "
                "automatically until you call `POST /logout`.",
    swagger_ui_parameters={"displayRequestDuration": True, "defaultModelsExpandDepth": -1},
)


def error(status, detail):
    return JSONResponse(status_code=status, content={"detail": detail})


@app.middleware("http")
async def catch_unexpected(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception:
        logger.exception("Unexpected application exception: %s %s", request.method, request.url.path)
        return error(500, "An unexpected error occurred")


app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY, max_age=3600, same_site="lax")


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    logger.error("Database operation failed: %s %s (%s)",
                 request.method, request.url.path, type(exc).__name__)
    return error(500, "An unexpected error occurred")


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Submitted values are left out so passwords are never echoed or logged.
    details = [{"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
    logger.warning("Invalid request data: %s %s fields=%s", request.method,
                   request.url.path, [d["loc"] for d in details])
    return error(422, details)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 401:
        event = ("Invalid login credentials" if request.url.path == "/login"
                 else "User attempted restricted access")
    elif exc.status_code == 403:
        role = request.session.get("role")
        event = ("Normal user attempted administrator operation"
                 if request.url.path.startswith("/admin") and role == "user"
                 else "Forbidden access attempt")
    else:
        event = str(exc.detail)
    logger.warning("%s: %s %s user_id=%s status=%s", event, request.method,
                   request.url.path, request.session.get("user_id"), exc.status_code)
    return error(exc.status_code, exc.detail)


def find_ticket(service, ticket_id):
    ticket = service.get(ticket_id)
    if ticket is None:
        raise HTTPException(404, "Ticket not found")
    return ticket


def owned_ticket(service, ticket_id, user):
    """404 if missing, 403 if it belongs to someone else (admins may access all)."""
    ticket = find_ticket(service, ticket_id)
    if user.role != "admin" and ticket.user_id != user.id:
        raise HTTPException(403, FORBIDDEN)
    return ticket


def save_changes(service, ticket, data, user):
    ticket = service.update(ticket, data)
    cache.invalidate(ticket.user_id)
    logger.info("Ticket updated successfully: ticket_id=%s by user_id=%s", ticket.id, user.id)
    return ticket


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/docs")


@app.post("/register", response_model=schemas.UserOut, status_code=201, tags=["Authentication"])
def register(data: schemas.UserRegister, db: Session = Depends(get_db)):
    if crud.get_user_by_email(db, data.email):
        raise HTTPException(409, "Email already registered")
    user = crud.create_user(db, data.name, data.email, hash_password(data.password))
    logger.info("New user registered: user_id=%s", user.id)
    return user


@app.post("/login", response_model=schemas.Message, tags=["Authentication"])
def login(data: schemas.UserLogin, request: Request, db: Session = Depends(get_db)):
    user = crud.get_user_by_email(db, data.email)
    if not user or not verify_password(data.password, user.password):
        raise HTTPException(401, "Invalid email or password")
    if not user.is_active:
        raise HTTPException(403, "Account is inactive")
    request.session.clear()
    request.session.update({"user_id": user.id, "role": user.role})
    logger.info("User logged in successfully: user_id=%s role=%s", user.id, user.role)
    return {"message": "Login successful"}


@app.post("/logout", response_model=schemas.Message, tags=["Authentication"])
def logout(request: Request, user: User = Depends(get_current_user)):
    request.session.clear()
    logger.info("User logged out: user_id=%s", user.id)
    return {"message": "Logout successful"}


@app.get("/dashboard", response_model=schemas.UserDashboard, tags=["User"])
def dashboard(user: User = Depends(require_user),
              service: TicketService = Depends(get_ticket_service)):
    tickets = service.list_for_user(user.id)
    count = lambda status: sum(t.status == status for t in tickets)
    logger.info("User dashboard viewed: user_id=%s", user.id)
    return {"message": "Welcome, {} (ID {})".format(user.name, user.id),
            "user_id": user.id, "user_name": user.name, "total_tickets": len(tickets),
            "open_tickets": count("Open"), "in_progress_tickets": count("In Progress"),
            "resolved_tickets": count("Resolved"), "recent_tickets": tickets[:5]}


@app.post("/tickets", response_model=schemas.TicketOut, status_code=201, tags=["Tickets"])
def create_ticket(data: schemas.TicketCreate, user: User = Depends(require_user),
                  service: TicketService = Depends(get_ticket_service)):
    ticket = service.create(user.id, data.model_dump())
    cache.invalidate(user.id)
    logger.info("Ticket created successfully: ticket_id=%s user_id=%s", ticket.id, user.id)
    return ticket


@app.get("/tickets", response_model=List[schemas.TicketOut], tags=["Tickets"])
def list_tickets(user: User = Depends(get_current_user),
                 service: TicketService = Depends(get_ticket_service)):
    tickets = cache.get(user.id)
    source = "cache"
    if tickets is None:
        source = "database"
        tickets = [schemas.TicketOut.model_validate(t) for t in service.list_for_user(user.id)]
        cache.put(user.id, tickets)
    logger.info("Tickets retrieved: user_id=%s count=%s source=%s", user.id, len(tickets), source)
    return tickets


@app.get("/tickets/{ticket_id}", response_model=schemas.TicketOut, tags=["Tickets"])
def get_ticket(ticket_id: int, user: User = Depends(get_current_user),
               service: TicketService = Depends(get_ticket_service)):
    ticket = owned_ticket(service, ticket_id, user)
    logger.info("Tickets retrieved: ticket_id=%s user_id=%s", ticket_id, user.id)
    return ticket


@app.put("/tickets/{ticket_id}", response_model=schemas.TicketOut, tags=["Tickets"])
def replace_ticket(ticket_id: int, data: schemas.TicketUpdate,
                   user: User = Depends(get_current_user),
                   service: TicketService = Depends(get_ticket_service)):
    ticket = owned_ticket(service, ticket_id, user)
    return save_changes(service, ticket, data.model_dump(), user)


@app.patch("/tickets/{ticket_id}", response_model=schemas.TicketOut, tags=["Tickets"])
def patch_ticket(ticket_id: int, data: schemas.TicketPatch,
                 user: User = Depends(get_current_user),
                 service: TicketService = Depends(get_ticket_service)):
    ticket = owned_ticket(service, ticket_id, user)
    return save_changes(service, ticket, data.model_dump(exclude_unset=True), user)


@app.delete("/tickets/{ticket_id}", response_model=schemas.Message, tags=["Tickets"])
def delete_ticket(ticket_id: int, user: User = Depends(get_current_user),
                  service: TicketService = Depends(get_ticket_service)):
    ticket = owned_ticket(service, ticket_id, user)
    owner_id = ticket.user_id
    service.delete(ticket)
    cache.invalidate(owner_id)
    logger.info("Ticket deleted: ticket_id=%s by user_id=%s", ticket_id, user.id)
    return {"message": "Ticket deleted successfully"}


@app.get("/admin/dashboard", response_model=schemas.AdminDashboard, tags=["Administrator"])
def admin_dashboard(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    count = lambda status: db.query(SupportTicket).filter(SupportTicket.status == status).count()
    logger.info("Administrator viewed dashboard: user_id=%s", admin.id)
    return {"total_users": db.query(User).count(), "total_tickets": db.query(SupportTicket).count(),
            "open_tickets": count("Open"), "in_progress_tickets": count("In Progress"),
            "resolved_tickets": count("Resolved"), "closed_tickets": count("Closed")}


@app.get("/admin/users", response_model=List[schemas.UserOut], tags=["Administrator"])
def admin_users(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    logger.info("Administrator viewed all users: user_id=%s", admin.id)
    return db.query(User).order_by(User.id).all()


@app.get("/admin/tickets", response_model=List[schemas.AdminTicketOut], tags=["Administrator"])
def admin_tickets(admin: User = Depends(require_admin),
                  service: TicketService = Depends(get_ticket_service)):
    logger.info("Administrator viewed all tickets: user_id=%s", admin.id)
    return service.list_all()


@app.patch("/admin/tickets/{ticket_id}", response_model=schemas.TicketOut, tags=["Administrator"])
def admin_patch(ticket_id: int, data: schemas.AdminTicketPatch,
                admin: User = Depends(require_admin),
                service: TicketService = Depends(get_ticket_service)):
    changes = data.model_dump(exclude_unset=True)
    ticket = save_changes(service, find_ticket(service, ticket_id), changes, admin)
    logger.info("Administrator updated ticket status/priority: ticket_id=%s changes=%s",
                ticket_id, changes)
    return ticket
