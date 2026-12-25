from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal, get_principal
from app.db.session import get_db
from app.schemas.contacts import ContactActionRequest, ContactActionRead, ContactParticipantRequest
from app.services.contact_action_service import action_for_contact_id, contact_action, add_contact_to_conversation

router = APIRouter(tags=["contacts"])


def action_response(action):
    return ContactActionRead(
        action_id=action.id, status=action.status, draft=action.content,
        contact_id=action.contact_id, conversation_id=action.conversation_id,
    )


@router.post("/contacts/{contact_id}/ping-call", response_model=ContactActionRead)
async def ping_call(contact_id: str, body: ContactActionRequest, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    action = await action_for_contact_id(db, principal, contact_id, "ping_call", body.topic, body.message, body.conversation_id)
    await db.commit()
    return action_response(action)


@router.post("/contacts/{contact_id}/message-request", response_model=ContactActionRead)
async def message_request(contact_id: str, body: ContactActionRequest, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    action = await action_for_contact_id(db, principal, contact_id, "message_request", body.topic, body.message, body.conversation_id)
    await db.commit()
    return action_response(action)


@router.post("/accounts/{account_id}/contacts/{contact_id}/ping-call", response_model=ContactActionRead, include_in_schema=False)
async def account_ping_call(account_id: str, contact_id: str, body: ContactActionRequest, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    action = await contact_action(db, principal, account_id, contact_id, "ping_call", body.topic, body.message, body.conversation_id)
    await db.commit()
    return action_response(action)


@router.post("/accounts/{account_id}/contacts/{contact_id}/message-request", response_model=ContactActionRead, include_in_schema=False)
async def account_message_request(account_id: str, contact_id: str, body: ContactActionRequest, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    action = await contact_action(db, principal, account_id, contact_id, "message_request", body.topic, body.message, body.conversation_id)
    await db.commit()
    return action_response(action)


@router.post("/conversations/{conversation_id}/participants/contact")
async def include_contact(conversation_id: str, body: ContactParticipantRequest, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    contact = await add_contact_to_conversation(db, principal, conversation_id, body.contact_id)
    await db.commit()
    return {"contact_id": contact.id, "conversation_id": conversation_id, "status": "added"}


@router.post("/conversations/{conversation_id}/contacts/{contact_id}", include_in_schema=False)
async def include_contact_compat(conversation_id: str, contact_id: str, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    contact = await add_contact_to_conversation(db, principal, conversation_id, contact_id)
    await db.commit()
    return {"contact_id": contact.id, "conversation_id": conversation_id, "status": "added"}
