"""Pydantic v2 request and response models."""
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, constr, field_validator, model_validator

Category = Literal["Technical", "Billing", "General"]
Priority = Literal["Low", "Medium", "High"]
Status = Literal["Open", "In Progress", "Resolved", "Closed"]
Name = constr(strip_whitespace=True, min_length=1, max_length=100)
Title = constr(strip_whitespace=True, min_length=1, max_length=150)
Description = constr(strip_whitespace=True, min_length=1, max_length=2000)


class UserRegister(BaseModel):
    name: Name
    email: EmailStr
    password: constr(min_length=8, max_length=64)


class UserLogin(BaseModel):
    email: EmailStr
    password: constr(min_length=1, max_length=64)


class TicketCreate(BaseModel):
    title: Title
    description: Description
    category: Category
    priority: Priority


class TicketUpdate(TicketCreate):
    """PUT: every editable field is required."""


class PartialModel(BaseModel):
    @field_validator("*", mode="before", check_fields=False)
    @classmethod
    def no_null(cls, value):
        if value is None:
            raise ValueError("Field cannot be null")
        return value

    @model_validator(mode="after")
    def at_least_one(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update")
        return self


class TicketPatch(PartialModel):
    title: Optional[Title] = None
    description: Optional[Description] = None
    category: Optional[Category] = None
    priority: Optional[Priority] = None


class AdminTicketPatch(PartialModel):
    model_config = ConfigDict(extra="forbid")
    status: Optional[Status] = None
    priority: Optional[Priority] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    role: str
    is_active: bool


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    category: str
    priority: str
    status: str
    user_id: int
    created_at: datetime
    updated_at: datetime


class AdminTicketOut(TicketOut):
    user: UserOut


class Message(BaseModel):
    message: str


class UserDashboard(BaseModel):
    message: str
    user_id: int
    user_name: str
    total_tickets: int
    open_tickets: int
    in_progress_tickets: int
    resolved_tickets: int
    recent_tickets: List[TicketOut]


class AdminDashboard(BaseModel):
    total_users: int
    total_tickets: int
    open_tickets: int
    in_progress_tickets: int
    resolved_tickets: int
    closed_tickets: int
