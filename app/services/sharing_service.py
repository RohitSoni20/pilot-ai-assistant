from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal
from app.db.models import Account, Conversation, ConversationPermission, new_id


async def can_read_conversation(db: AsyncSession, principal: Principal, conversation: Conversation) -> bool:
    if principal.tenant_id != conversation.tenant_id or conversation.archived_ts is not None:
        return False
    account_active = await db.scalar(select(Account.id).where(
        Account.id == conversation.account_id, Account.tenant_id == principal.tenant_id,
        Account.deleted_ts.is_(None),
    ))
    if account_active is None:
        return False
    if principal.role == "ADMIN" or principal.user_id == conversation.owner_user_id:
        return True
    permission = await db.scalar(select(ConversationPermission).where(
        ConversationPermission.tenant_id == principal.tenant_id,
        ConversationPermission.conversation_id == conversation.id,
        ConversationPermission.user_id == principal.user_id,
        ConversationPermission.status == "approved",
        ConversationPermission.role.in_(["viewer", "editor"]),
    ))
    return permission is not None


async def can_write_conversation(db: AsyncSession, principal: Principal, conversation: Conversation) -> bool:
    if principal.role == "VIEWER" or principal.tenant_id != conversation.tenant_id or conversation.archived_ts is not None:
        return False
    account_active = await db.scalar(select(Account.id).where(
        Account.id == conversation.account_id, Account.tenant_id == principal.tenant_id,
        Account.deleted_ts.is_(None),
    ))
    if account_active is None:
        return False
    if principal.role == "ADMIN" or principal.user_id == conversation.owner_user_id:
        return True
    permission = await db.scalar(select(ConversationPermission).where(
        ConversationPermission.tenant_id == principal.tenant_id,
        ConversationPermission.conversation_id == conversation.id,
        ConversationPermission.user_id == principal.user_id,
        ConversationPermission.status == "approved",
        ConversationPermission.role == "editor",
    ))
    return permission is not None


async def require_conversation(db: AsyncSession, principal: Principal, conversation_id: str, *, write: bool = False) -> Conversation:
    conversation = await db.scalar(select(Conversation).where(
        Conversation.id == conversation_id, Conversation.tenant_id == principal.tenant_id,
        Conversation.archived_ts.is_(None),
    ))
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    allowed = await (can_write_conversation(db, principal, conversation) if write else can_read_conversation(db, principal, conversation))
    if not allowed:
        raise HTTPException(status_code=403, detail="Conversation access has not been approved")
    return conversation


async def request_share(db: AsyncSession, principal: Principal, conversation: Conversation, target_user_id: str, role: str) -> ConversationPermission:
    existing = await db.scalar(select(ConversationPermission).where(
        ConversationPermission.conversation_id == conversation.id,
        ConversationPermission.user_id == target_user_id,
        ConversationPermission.tenant_id == principal.tenant_id,
    ))
    if existing:
        existing.role, existing.status, existing.granted_by = role, "pending", principal.user_id
        return existing
    permission = ConversationPermission(
        id=new_id(), tenant_id=principal.tenant_id, conversation_id=conversation.id,
        user_id=target_user_id, granted_by=principal.user_id, role=role, status="pending",
    )
    db.add(permission)
    await db.flush()
    return permission


async def decide_share(db: AsyncSession, principal: Principal, permission: ConversationPermission, decision: str) -> ConversationPermission:
    conversation = await db.get(Conversation, permission.conversation_id)
    if principal.role != "ADMIN" and (conversation is None or conversation.owner_user_id != principal.user_id):
        raise HTTPException(status_code=403, detail="Only the conversation owner or an admin can approve sharing")
    if decision not in {"approved", "revoked"}:
        raise HTTPException(status_code=422, detail="Unsupported sharing decision")
    permission.status = decision
    return permission
