from pydantic import Field

from app.schemas.common import StrictModel


class ContactActionRequest(StrictModel):
    conversation_id: str | None = Field(default=None, max_length=160)
    topic: str = Field(default="", max_length=500)
    message: str = Field(default="", max_length=3000)


class ContactParticipantRequest(StrictModel):
    contact_id: str = Field(min_length=1, max_length=160)


class ContactActionRead(StrictModel):
    action_id: str
    status: str
    draft: str
    contact_id: str
    conversation_id: str | None
