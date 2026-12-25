from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def new_id() -> str:
    return str(uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(160), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(160), index=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    role: Mapped[str] = mapped_column(String(32), default="ACCOUNT_MANAGER")
    display_name: Mapped[str] = mapped_column(String(200), default="")
    created_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[str] = mapped_column(String(160), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(String(160), index=True)
    owner_user_id: Mapped[str] = mapped_column(String(160), index=True)
    name: Mapped[str] = mapped_column(String(200))
    industry: Mapped[str] = mapped_column(String(200), default="")
    renewal_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    health: Mapped[str] = mapped_column(String(40), default="On track")
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    deleted_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

class Contact(Base):
    __tablename__ = "contacts"
    id: Mapped[str] = mapped_column(String(160), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(String(160), index=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(160), default="")
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(80), nullable=True)
    preference: Mapped[str] = mapped_column(Text, default="")
    created_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[str] = mapped_column(String(160), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(String(160), index=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    owner_user_id: Mapped[str] = mapped_column(String(160), index=True)
    title: Mapped[str] = mapped_column(String(240), default="New conversation")
    created_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    archived_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ConversationParticipant(Base):
    __tablename__ = "conversation_participants"
    __table_args__ = (UniqueConstraint("conversation_id", "contact_id", name="uq_conversation_contact"),)
    id: Mapped[str] = mapped_column(String(160), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(String(160), index=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    contact_id: Mapped[str] = mapped_column(ForeignKey("contacts.id", ondelete="CASCADE"), index=True)
    added_by: Mapped[str] = mapped_column(String(160))
    added_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ConversationPermission(Base):
    __tablename__ = "conversation_permissions"
    __table_args__ = (UniqueConstraint("conversation_id", "user_id", name="uq_conversation_permission_user"),)
    id: Mapped[str] = mapped_column(String(160), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(String(160), index=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(160), index=True)
    granted_by: Mapped[str] = mapped_column(String(160))
    role: Mapped[str] = mapped_column(String(20), default="viewer")
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_session_time", "conversation_id", "created_ts"),)
    id: Mapped[str] = mapped_column(String(160), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(String(160), index=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(160), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    created_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sources_json: Mapped[list] = mapped_column(JSON, default=list)
    abstained: Mapped[bool] = mapped_column(Boolean, default=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)


class Fact(Base):
    __tablename__ = "facts_and_preferences"
    __table_args__ = (Index("ix_facts_scope", "tenant_id", "user_id", "account_id", "valid_to_ts"),)
    id: Mapped[str] = mapped_column(String(160), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(String(160), index=True)
    user_id: Mapped[str] = mapped_column(String(160), index=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    conversation_id: Mapped[str | None] = mapped_column(ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True, index=True)
    text: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(40), default="account_detail")
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    source_msg_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    valid_from_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_to_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    created_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ContactAction(Base):
    __tablename__ = "contact_actions"
    id: Mapped[str] = mapped_column(String(160), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(String(160), index=True)
    contact_id: Mapped[str] = mapped_column(ForeignKey("contacts.id", ondelete="CASCADE"), index=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    conversation_id: Mapped[str | None] = mapped_column(ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True)
    requested_by: Mapped[str] = mapped_column(String(160))
    action_type: Mapped[str] = mapped_column(String(40))
    content: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(24), default="drafted")
    created_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(160), primary_key=True, default=new_id)
    timestamp: Mapped[str] = mapped_column(String(40))
    user_id: Mapped[str] = mapped_column(String(160), index=True)
    tenant_id: Mapped[str] = mapped_column(String(160), index=True)
    role: Mapped[str] = mapped_column(String(32))
    action: Mapped[str] = mapped_column(String(160))
    resource_id: Mapped[str] = mapped_column(String(160), default="")
    status: Mapped[str] = mapped_column(String(32))
    client_ip: Mapped[str] = mapped_column(String(80), default="")
    guardrail_flag: Mapped[str] = mapped_column(String(80), default="")
    trace_id: Mapped[str] = mapped_column(String(80), default="")


