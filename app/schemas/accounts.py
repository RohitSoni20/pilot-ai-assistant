from datetime import datetime

from pydantic import EmailStr, Field

from app.schemas.common import StrictModel


class AccountCreate(StrictModel):
    id: str | None = Field(default=None, max_length=160)
    name: str = Field(min_length=1, max_length=200)
    industry: str = Field(default="", max_length=200)
    renewal_date: datetime | None = None
    health: str = Field(default="On track", max_length=40)


class AccountUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    industry: str | None = Field(default=None, max_length=200)
    renewal_date: datetime | None = None
    health: str | None = Field(default=None, max_length=40)


class AccountRead(StrictModel):
    id: str
    name: str
    industry: str
    renewal_date: datetime | None
    health: str


class ContactCreate(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    role: str = Field(default="", max_length=160)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=80)
    preference: str = Field(default="", max_length=2000)


class ContactRead(StrictModel):
    id: str
    account_id: str
    name: str
    role: str
    email: str | None
    phone: str | None
    preference: str


class MemoryCreate(StrictModel):
    text: str = Field(min_length=8, max_length=5000)
    category: str = Field(default="account_detail", min_length=1, max_length=40)


class MemoryRead(StrictModel):
    id: str
    account_id: str
    text: str
    category: str
    source: str
    updated_at: str
    pinned: bool


class BootstrapContact(StrictModel):
    id: str
    name: str
    role: str
    preference: str
    initials: str
    color: str


class BootstrapAccount(StrictModel):
    id: str
    name: str
    industry: str
    initials: str
    color: str
    renewal: str
    health: str


class BootstrapResponse(StrictModel):
    accounts: list[BootstrapAccount]
    contacts: dict[str, list[BootstrapContact]]
    memories: dict[str, list[dict]]
    sessions: list[dict]
    messages: dict[str, list[dict]]
    highlights: dict[str, list[str]]
