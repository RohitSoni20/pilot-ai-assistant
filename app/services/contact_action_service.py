from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_audit import audit_event
from app.core.security import Principal
from app.db.models import Account, Contact, ContactAction, ConversationParticipant, Message
from app.services.sharing_service import require_conversation


async def contact_action(db: AsyncSession, principal: Principal, account_id: str, contact_id: str, action_type: str, topic: str, message: str, conversation_id: str | None):
    if principal.role == "VIEWER":
        raise HTTPException(status_code=403, detail="Viewer access is read-only")
    account = await db.scalar(select(Account).where(Account.id == account_id, Account.tenant_id == principal.tenant_id, Account.deleted_ts.is_(None)))
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    if principal.role != "ADMIN" and account.owner_user_id != principal.user_id:
        if not conversation_id:
            raise HTTPException(status_code=403, detail="Account access has not been assigned")
        conversation = await require_conversation(db, principal, conversation_id, write=True)
        if conversation.account_id != account_id:
            raise HTTPException(status_code=400, detail="Conversation belongs to another account")
    contact = await db.scalar(select(Contact).where(
        Contact.id == contact_id, Contact.account_id == account_id, Contact.tenant_id == principal.tenant_id,
    ))
    if contact is None:
        raise HTTPException(status_code=404, detail="Contact not found for this account")
    if conversation_id:
        conversation = await require_conversation(db, principal, conversation_id, write=True)
        if conversation.account_id != account_id:
            raise HTTPException(status_code=400, detail="Conversation belongs to another account")
    preference = contact.preference or "Use the contact's recorded channel preference."
    if action_type == "ping_call":
        draft = "Call request for " + contact.name + ". Topic: " + (topic or "account follow-up") + ". Preference: " + preference
    else:
        draft = "Message to " + contact.name + ": " + (message or topic or "Could we find a time to connect?") + " Preference: " + preference
    action = ContactAction(
        tenant_id=principal.tenant_id, contact_id=contact.id, account_id=account_id,
        conversation_id=conversation_id, requested_by=principal.user_id, action_type=action_type,
        content=draft, status="drafted",
    )
    db.add(action)
    if action_type == "ping_call" and conversation_id:
        db.add(Message(
            tenant_id=principal.tenant_id, account_id=account_id, conversation_id=conversation_id,
            user_id=principal.user_id, role="system",
            content="Call request drafted for " + contact.name + ".",
        ))
    await audit_event(
        db, user_id=principal.user_id, tenant_id=principal.tenant_id, role=principal.role,
        action="contact." + action_type, resource_id=contact.id, status="drafted",
    )
    await db.flush()
    return action


async def action_for_contact_id(db: AsyncSession, principal: Principal, contact_id: str, action_type: str, topic: str, message: str, conversation_id: str | None):
    contact = await db.scalar(select(Contact).where(Contact.id == contact_id, Contact.tenant_id == principal.tenant_id))
    if contact is None:
        raise HTTPException(status_code=404, detail="Contact not found")
    return await contact_action(db, principal, contact.account_id, contact.id, action_type, topic, message, conversation_id)


async def add_contact_to_conversation(db: AsyncSession, principal: Principal, conversation_id: str, contact_id: str):
    conversation = await require_conversation(db, principal, conversation_id, write=True)
    contact = await db.scalar(select(Contact).where(
        Contact.id == contact_id, Contact.account_id == conversation.account_id,
        Contact.tenant_id == principal.tenant_id,
    ))
    if contact is None:
        raise HTTPException(status_code=404, detail="Contact not found for this conversation account")
    existing = await db.scalar(select(ConversationParticipant).where(
        ConversationParticipant.conversation_id == conversation_id,
        ConversationParticipant.contact_id == contact_id,
    ))
    if existing:
        return contact
    db.add(ConversationParticipant(
        tenant_id=principal.tenant_id, conversation_id=conversation_id,
        contact_id=contact_id, added_by=principal.user_id,
    ))
    db.add(Message(
        tenant_id=principal.tenant_id, account_id=conversation.account_id,
        conversation_id=conversation_id, user_id=principal.user_id, role="system",
        content=contact.name + " was added to this conversation.",
    ))
    await db.flush()
    return contact


