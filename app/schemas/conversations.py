from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import StrictModel


class ConversationCreate(StrictModel):
    account_id: str = Field(min_length=1, max_length=160)
    title: str = Field(default="New conversation", max_length=240)


class ConversationRead(StrictModel):
    id: str
    account_id: str
    owner_user_id: str
    title: str
    created_ts: datetime
    updated_ts: datetime


class ShareRequestIn(StrictModel):
    target_user_id: str = Field(min_length=1, max_length=160)
    role: Literal["viewer", "editor"] = "editor"


class SharePermissionRead(StrictModel):
    id: str
    conversation_id: str
    user_id: str
    role: Literal["viewer", "editor"]
    status: Literal["pending", "approved", "revoked"]
    granted_by: str


class ShareDecisionIn(StrictModel):
    permission_id: str | None = Field(default=None, max_length=160)
    decision: Literal["approved", "revoked"] = "approved"


class MessageRead(StrictModel):
    id: str
    conversation_id: str
    account_id: str
    user_id: str
    role: Literal["user", "assistant", "system"]
    content: str
    created_ts: datetime
    input_tokens: int | None
    sources_json: list
    abstained: bool
