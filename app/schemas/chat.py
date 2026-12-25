from datetime import datetime
from typing import Annotated

from pydantic import Field, StringConstraints

from app.schemas.common import SourceRef, StrictModel, StreamChunk


class ChatRequest(StrictModel):
    user_id: str | None = Field(default=None, max_length=160)
    session_id: Annotated[str, StringConstraints(min_length=1, max_length=160)]
    account_id: Annotated[str, StringConstraints(min_length=1, max_length=160)]
    message: Annotated[str, StringConstraints(min_length=1, max_length=12000)]
    ts: datetime


class ChatResponse(StrictModel):
    session_id: str
    account_id: str
    message_id: str
    text: str
    input_tokens: int = Field(ge=0, le=8000)
    sources: list[SourceRef] = Field(default_factory=list)
    abstained: bool = False


__all__ = ["ChatRequest", "ChatResponse", "StreamChunk"]
