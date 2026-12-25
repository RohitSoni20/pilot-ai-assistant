from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal, get_principal
from app.db.models import Account, Contact, Conversation, ConversationPermission, Fact, Message
from app.db.session import get_db
from app.schemas.accounts import BootstrapResponse
from app.services.sharing_service import can_read_conversation

router = APIRouter(tags=["bootstrap"])


@router.get("/bootstrap", response_model=BootstrapResponse)
async def bootstrap(db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    query = select(Account).where(Account.tenant_id == principal.tenant_id, Account.deleted_ts.is_(None))
    if principal.role != "ADMIN":
        shared_accounts = select(Conversation.account_id).join(
            ConversationPermission, ConversationPermission.conversation_id == Conversation.id,
        ).where(
            Conversation.tenant_id == principal.tenant_id,
            ConversationPermission.tenant_id == principal.tenant_id,
            ConversationPermission.user_id == principal.user_id,
            ConversationPermission.status == "approved",
        )
        query = query.where(Account.id.in_(shared_accounts)) if principal.role != "ACCOUNT_MANAGER" else query.where(or_(Account.owner_user_id == principal.user_id, Account.id.in_(shared_accounts)))
    accounts = (await db.execute(query.order_by(Account.name))).scalars().all()
    contacts_by_account = {}
    memories_by_account = {}
    highlights_by_account = {}
    for account in accounts:
        contacts = (await db.execute(select(Contact).where(
            Contact.tenant_id == principal.tenant_id, Contact.account_id == account.id,
        ).order_by(Contact.name))).scalars().all()
        contacts_by_account[account.id] = [{
            "id": item.id, "name": item.name, "role": item.role,
            "preference": item.preference, "initials": "".join(part[0] for part in item.name.split()[:2]).upper(),
            "color": "clay" if account.id == "acme" else "sage" if account.id == "contoso" else "blue",
        } for item in contacts]
        facts = (await db.execute(select(Fact).where(
            Fact.tenant_id == principal.tenant_id,
            Fact.user_id.in_({principal.user_id, account.owner_user_id}),
            Fact.account_id == account.id, Fact.valid_to_ts.is_(None),
        ).order_by(Fact.valid_from_ts.desc()))).scalars().all()
        memories_by_account[account.id] = [{
            "id": fact.id, "account_id": account.id, "text": fact.text,
            "category": fact.category, "source": "Account memory",
            "updated_at": fact.valid_from_ts.isoformat(), "pinned": True,
        } for fact in facts]
        highlights_by_account[account.id] = [fact.text for fact in facts[:5]]

    all_conversations = (await db.execute(select(Conversation).where(
        Conversation.tenant_id == principal.tenant_id,
    ).order_by(Conversation.updated_ts.desc()))).scalars().all()
    visible = []
    for conversation in all_conversations:
        if await can_read_conversation(db, principal, conversation):
            visible.append(conversation)
    sessions = []
    messages_by_session = {}
    for conversation in visible:
        account = next((item for item in accounts if item.id == conversation.account_id), None)
        if account is None:
            continue
        rows = (await db.execute(select(Message).where(
            Message.tenant_id == principal.tenant_id, Message.conversation_id == conversation.id,
        ).order_by(Message.created_ts))).scalars().all()
        visible_rows = [row for row in rows if row.role in {"user", "assistant"}]
        last = visible_rows[-1] if visible_rows else None
        sessions.append({
            "id": conversation.id, "account_id": conversation.account_id, "title": conversation.title,
            "owner_user_id": conversation.owner_user_id,
            "updated_at": "Today", "preview": (last.content[:100] if last else "Continue this conversation"),
            "kind": "Meeting prep" if "prep" in conversation.title.lower() else "Follow-up",
        })
        messages_by_session[conversation.id] = [{
            "id": row.id, "role": row.role, "content": row.content,
            "created_at": row.created_ts.isoformat(),
            "sources": row.sources_json or [], "abstained": row.abstained,
        } for row in visible_rows]

    today = datetime.now(timezone.utc).date()
    account_data = []
    for account in accounts:
        initials = "".join(part[0] for part in account.name.split()[:2]).upper()
        renewal = "Renews in " + str(max(0, (account.renewal_date.date() - today).days)) + " days" if account.renewal_date else "Renewal date not set"
        account_data.append({
            "id": account.id, "name": account.name, "industry": account.industry,
            "initials": initials, "color": "clay" if account.id == "acme" else "sage" if account.id == "contoso" else "blue",
            "renewal": renewal, "health": account.health,
        })
    return BootstrapResponse(
        accounts=account_data, contacts=contacts_by_account, memories=memories_by_account,
        sessions=sessions, messages=messages_by_session, highlights=highlights_by_account,
    )


