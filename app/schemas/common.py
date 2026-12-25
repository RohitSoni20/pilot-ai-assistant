from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, from_attributes=True)


class SourceRef(StrictModel):
    label: str = Field(max_length=160)
    fact_id: str | None = None


class MemoryUpdate(StrictModel):
    id: str
    account_id: str
    text: str
    category: str
    source: str
    updated_at: str
    pinned: bool = True


class StreamChunk(StrictModel):
    token: str | None = None
    done: bool = False
    input_tokens: int | None = Field(default=None, ge=0, le=8000)
    sources: list[SourceRef] | None = None
    abstained: bool | None = None
    memory_updates: list[MemoryUpdate] | None = None


class ErrorResponse(StrictModel):
    detail: str


class HealthResponse(StrictModel):
    status: Literal["ok", "not_ready"]
    app: str
    timestamp: datetime
