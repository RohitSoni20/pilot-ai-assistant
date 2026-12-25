from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_audit import audit_event
from app.core.security import Principal, get_principal, require_roles
from app.db.models import Account, Conversation, ConversationPermission, Message, new_id, utc_now
from app.db.session import get_db
from app.schemas.conversations import ConversationCreate, ConversationRead, MessageRead, ShareDecisionIn, SharePermissionRead, ShareRequestIn
from app.services.sharing_service import can_read_conversation, decide_share, request_share, require_conversation

router = APIRouter(prefix="/conversations", tags=["conversations"])


async def _find_permission(db: AsyncSession, principal: Principal, conversation_id: str, permission_id: str | None):
    query = select(ConversationPermission).where(
        ConversationPermission.conversation_id == conversation_id,
        ConversationPermission.tenant_id == principal.tenant_id,
    )
    if permission_id:
        query = query.where(ConversationPermission.id == permission_id)
    permission = await db.scalar(query)
    if permission is None:
        raise HTTPException(status_code=404, detail="Sharing request not found")
    return permission


@router.get("", response_model=list[ConversationRead])
async def list_conversations(db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    rows = (await db.execute(select(Conversation).join(
        Account, Account.id == Conversation.account_id,
    ).where(
        Conversation.tenant_id == principal.tenant_id,
        Conversation.archived_ts.is_(None), Account.deleted_ts.is_(None),
    ).order_by(Conversation.updated_ts.desc()))).scalars().all()
    output = []
    for item in rows:
        if await can_read_conversation(db, principal, item):
            output.append(item)
    return output


@router.post("", response_model=ConversationRead, status_code=201)
async def create_conversation(body: ConversationCreate, db: AsyncSession = Depends(get_db), principal: Principal = Depends(require_roles("ADMIN", "ACCOUNT_MANAGER"))):
    account = await db.scalar(select(Account).where(
        Account.id == body.account_id, Account.tenant_id == principal.tenant_id,
        Account.deleted_ts.is_(None),
    ))
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    if principal.role != "ADMIN" and account.owner_user_id != principal.user_id:
        raise HTTPException(status_code=403, detail="Account access has not been assigned")
    conversation = Conversation(
        id=new_id(), tenant_id=principal.tenant_id, account_id=account.id,
        owner_user_id=principal.user_id, title=body.title,
    )
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    return conversation


@router.get("/{conversation_id}", response_model=ConversationRead)
async def get_conversation(conversation_id: str, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    return await require_conversation(db, principal, conversation_id)


@router.get("/{conversation_id}/messages", response_model=list[MessageRead])
async def get_messages(conversation_id: str, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    await require_conversation(db, principal, conversation_id)
    return (await db.execute(select(Message).where(
        Message.conversation_id == conversation_id, Message.tenant_id == principal.tenant_id,
    ).order_by(Message.created_ts))).scalars().all()


@router.delete("/{conversation_id}", status_code=204)
async def archive_conversation(conversation_id: str, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    conversation = await require_conversation(db, principal, conversation_id, write=True)
    conversation.archived_ts = utc_now()
    await audit_event(
        db, user_id=principal.user_id, tenant_id=principal.tenant_id, role=principal.role,
        action="conversation.archived", resource_id=conversation.id,
    )
    await db.commit()


@router.post("/{conversation_id}/share-request", response_model=SharePermissionRead, status_code=201)
async def share_request(conversation_id: str, body: ShareRequestIn, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    conversation = await db.scalar(select(Conversation).join(
        Account, Account.id == Conversation.account_id,
    ).where(
        Conversation.id == conversation_id, Conversation.tenant_id == principal.tenant_id,
        Conversation.archived_ts.is_(None), Account.deleted_ts.is_(None),
    ))
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    owner_or_admin = principal.role == "ADMIN" or principal.user_id == conversation.owner_user_id
    if not owner_or_admin and body.target_user_id != principal.user_id:
        raise HTTPException(status_code=403, detail="Account managers can request access only for themselves")
    permission = await request_share(db, principal, conversation, body.target_user_id, body.role)
    await audit_event(
        db, user_id=principal.user_id, tenant_id=principal.tenant_id, role=principal.role,
        action="conversation.share_requested", resource_id=conversation.id, status="pending",
    )
    await db.commit()
    await db.refresh(permission)
    return permission


@router.get("/{conversation_id}/sharing", response_model=list[SharePermissionRead])
async def list_sharing(conversation_id: str, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    conversation = await require_conversation(db, principal, conversation_id)
    if principal.role != "ADMIN" and conversation.owner_user_id != principal.user_id:
        raise HTTPException(status_code=403, detail="Only the owner or an admin can view sharing requests")
    return (await db.execute(select(ConversationPermission).where(
        ConversationPermission.conversation_id == conversation_id,
        ConversationPermission.tenant_id == principal.tenant_id,
    ).order_by(ConversationPermission.created_ts))).scalars().all()


async def _approve(conversation_id: str, body: ShareDecisionIn, db: AsyncSession, principal: Principal):
    conversation = await require_conversation(db, principal, conversation_id)
    if principal.role != "ADMIN" and principal.user_id != conversation.owner_user_id:
        raise HTTPException(status_code=403, detail="Only the owner or an admin can approve sharing")
    if body.decision != "approved":
        raise HTTPException(status_code=422, detail="Use DELETE /share/{target_user_id} to revoke access")
    permission = await _find_permission(db, principal, conversation_id, body.permission_id)
    await decide_share(db, principal, permission, "approved")
    await audit_event(
        db, user_id=principal.user_id, tenant_id=principal.tenant_id, role=principal.role,
        action="conversation.share_approved", resource_id=conversation_id,
    )
    await db.commit()
    await db.refresh(permission)
    return permission


@router.post("/{conversation_id}/share-approve", response_model=SharePermissionRead)
async def share_approve(conversation_id: str, body: ShareDecisionIn, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    if not body.permission_id:
        raise HTTPException(status_code=422, detail="permission_id is required")
    return await _approve(conversation_id, body, db, principal)


@router.post("/{conversation_id}/share-approve/{permission_id}", response_model=SharePermissionRead, include_in_schema=False)
async def share_approve_compat(conversation_id: str, permission_id: str, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    return await _approve(conversation_id, ShareDecisionIn(permission_id=permission_id), db, principal)


@router.delete("/{conversation_id}/share/{target_user_id}", response_model=SharePermissionRead)
async def share_revoke(conversation_id: str, target_user_id: str, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    conversation = await require_conversation(db, principal, conversation_id)
    if principal.role != "ADMIN" and principal.user_id != conversation.owner_user_id:
        raise HTTPException(status_code=403, detail="Only the owner or an admin can revoke sharing")
    permission = await db.scalar(select(ConversationPermission).where(
        ConversationPermission.conversation_id == conversation_id,
        ConversationPermission.user_id == target_user_id,
        ConversationPermission.tenant_id == principal.tenant_id,
    ))
    if permission is None:
        raise HTTPException(status_code=404, detail="Sharing permission not found")
    await decide_share(db, principal, permission, "revoked")
    await audit_event(
        db, user_id=principal.user_id, tenant_id=principal.tenant_id, role=principal.role,
        action="conversation.share_revoked", resource_id=conversation_id,
    )
    await db.commit()
    await db.refresh(permission)
    return permission
