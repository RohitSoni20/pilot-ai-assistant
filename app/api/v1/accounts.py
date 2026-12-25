import asyncio

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_account
from app.core.logging_audit import audit_event
from app.core.security import Principal, get_principal, require_roles
from app.db.models import Account, Contact, Conversation, ConversationPermission, Fact, new_id, utc_now
from app.db.session import get_db
from app.schemas.accounts import AccountCreate, AccountRead, AccountUpdate, ContactCreate, ContactRead, MemoryCreate, MemoryRead
from app.services.vector_store import azure_search, local_search

router = APIRouter(prefix="/accounts", tags=["accounts"])


def _visible_account_query(principal: Principal):
    query = select(Account).where(Account.tenant_id == principal.tenant_id, Account.deleted_ts.is_(None))
    if principal.role == "ADMIN":
        return query
    shared_accounts = select(Conversation.account_id).join(
        ConversationPermission, ConversationPermission.conversation_id == Conversation.id,
    ).where(
        Conversation.tenant_id == principal.tenant_id,
        ConversationPermission.tenant_id == principal.tenant_id,
        ConversationPermission.user_id == principal.user_id,
        ConversationPermission.status == "approved",
    )
    if principal.role == "ACCOUNT_MANAGER":
        return query.where(or_(Account.owner_user_id == principal.user_id, Account.id.in_(shared_accounts)))
    return query.where(Account.id.in_(shared_accounts))


async def get_manageable_account(account_id: str, db: AsyncSession = Depends(get_db), principal: Principal = Depends(require_roles("ADMIN", "ACCOUNT_MANAGER"))) -> Account:
    account = await db.scalar(select(Account).where(
        Account.id == account_id, Account.tenant_id == principal.tenant_id, Account.deleted_ts.is_(None),
    ))
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    if principal.role != "ADMIN" and account.owner_user_id != principal.user_id:
        raise HTTPException(status_code=403, detail="Only the account owner or an admin can change this account")
    return account


@router.get("", response_model=list[AccountRead])
async def list_accounts(db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)):
    return (await db.execute(_visible_account_query(principal).order_by(Account.name))).scalars().all()


@router.post("", response_model=AccountRead, status_code=201)
async def create_account(body: AccountCreate, db: AsyncSession = Depends(get_db), principal: Principal = Depends(require_roles("ADMIN", "ACCOUNT_MANAGER"))):
    account = Account(
        id=body.id or new_id(), tenant_id=principal.tenant_id, owner_user_id=principal.user_id,
        name=body.name, industry=body.industry, renewal_date=body.renewal_date, health=body.health,
    )
    db.add(account)
    try:
        await db.flush()
        await audit_event(
            db, user_id=principal.user_id, tenant_id=principal.tenant_id, role=principal.role,
            action="account.created", resource_id=account.id,
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Account ID already exists") from exc
    await db.refresh(account)
    return account


@router.get("/{account_id}", response_model=AccountRead)
async def get_account(account: Account = Depends(get_current_account)):
    return account


@router.patch("/{account_id}", response_model=AccountRead)
async def update_account(
    body: AccountUpdate,
    account: Account = Depends(get_manageable_account),
    db: AsyncSession = Depends(get_db),
    principal: Principal = Depends(get_principal),
):
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None or field == "renewal_date":
            setattr(account, field, value)
    account.updated_ts = utc_now()
    await audit_event(db, user_id=principal.user_id, tenant_id=principal.tenant_id, role=principal.role, action="account.updated", resource_id=account.id)
    await db.commit()
    await db.refresh(account)
    return account


@router.delete("/{account_id}", status_code=204)
async def delete_account(
    account: Account = Depends(get_manageable_account),
    db: AsyncSession = Depends(get_db),
    principal: Principal = Depends(get_principal),
):
    account.deleted_ts = utc_now()
    account.updated_ts = account.deleted_ts
    await audit_event(db, user_id=principal.user_id, tenant_id=principal.tenant_id, role=principal.role, action="account.soft_deleted", resource_id=account.id)
    await db.commit()


@router.get("/{account_id}/contacts", response_model=list[ContactRead])
async def list_contacts(account: Account = Depends(get_current_account), db: AsyncSession = Depends(get_db)):
    return (await db.execute(select(Contact).where(
        Contact.tenant_id == account.tenant_id, Contact.account_id == account.id,
    ).order_by(Contact.name))).scalars().all()


@router.post("/{account_id}/contacts", response_model=ContactRead, status_code=201)
async def create_contact(
    body: ContactCreate,
    account: Account = Depends(get_manageable_account),
    db: AsyncSession = Depends(get_db),
    principal: Principal = Depends(get_principal),
):
    contact = Contact(
        tenant_id=principal.tenant_id, account_id=account.id, name=body.name,
        role=body.role, email=str(body.email) if body.email else None, phone=body.phone, preference=body.preference,
    )
    db.add(contact)
    await db.flush()
    await audit_event(db, user_id=principal.user_id, tenant_id=principal.tenant_id, role=principal.role, action="contact.created", resource_id=contact.id)
    await db.commit()
    await db.refresh(contact)
    return contact


async def _can_write_account_memory(db: AsyncSession, account: Account, principal: Principal) -> bool:
    if principal.role == "ADMIN" or account.owner_user_id == principal.user_id:
        return True
    if principal.role not in {"ACCOUNT_MANAGER", "COLLABORATOR"}:
        return False
    permission = await db.scalar(select(ConversationPermission.id).join(
        Conversation, Conversation.id == ConversationPermission.conversation_id,
    ).where(
        Conversation.tenant_id == principal.tenant_id,
        Conversation.account_id == account.id,
        Conversation.archived_ts.is_(None),
        ConversationPermission.tenant_id == principal.tenant_id,
        ConversationPermission.user_id == principal.user_id,
        ConversationPermission.role == "editor",
        ConversationPermission.status == "approved",
    ))
    return permission is not None


def _memory_read(fact: Fact) -> dict:
    return {
        "id": fact.id,
        "account_id": fact.account_id,
        "text": fact.text,
        "category": fact.category,
        "source": "Pinned by you" if fact.metadata_json.get("source") == "ui" else "Account memory",
        "updated_at": fact.valid_from_ts.isoformat(),
        "pinned": True,
    }


@router.get("/{account_id}/memories", response_model=list[MemoryRead])
async def list_memories(
    account: Account = Depends(get_current_account),
    db: AsyncSession = Depends(get_db),
    principal: Principal = Depends(get_principal),
):
    rows = (await db.execute(select(Fact).where(
        Fact.tenant_id == principal.tenant_id,
        Fact.user_id.in_({principal.user_id, account.owner_user_id}),
        Fact.account_id == account.id,
        Fact.valid_to_ts.is_(None),
    ).order_by(Fact.valid_from_ts.desc()))).scalars().all()
    return [_memory_read(fact) for fact in rows]


@router.post("/{account_id}/memories", response_model=MemoryRead, status_code=201)
async def create_memory(
    body: MemoryCreate,
    account: Account = Depends(get_current_account),
    db: AsyncSession = Depends(get_db),
    principal: Principal = Depends(get_principal),
):
    if not await _can_write_account_memory(db, account, principal):
        raise HTTPException(status_code=403, detail="Only an account owner, admin, or approved conversation editor can add memory")
    fact = Fact(
        tenant_id=principal.tenant_id,
        user_id=principal.user_id,
        account_id=account.id,
        text=body.text.strip(),
        category=body.category,
        confidence=1.0,
        valid_from_ts=utc_now(),
        metadata_json={"source": "ui"},
    )
    db.add(fact)
    await db.flush()
    await audit_event(
        db, user_id=principal.user_id, tenant_id=principal.tenant_id, role=principal.role,
        action="account.memory_added", resource_id=fact.id,
    )
    await db.commit()
    await db.refresh(fact)
    await asyncio.to_thread(local_search.index_fact, fact)
    await azure_search.index_fact(fact)
    return _memory_read(fact)


@router.delete("/{account_id}/memories/{fact_id}", status_code=204)
async def archive_memory(
    fact_id: str,
    account: Account = Depends(get_current_account),
    db: AsyncSession = Depends(get_db),
    principal: Principal = Depends(get_principal),
):
    if not await _can_write_account_memory(db, account, principal):
        raise HTTPException(status_code=403, detail="Only an account owner, admin, or approved conversation editor can archive memory")
    fact = await db.scalar(select(Fact).where(
        Fact.id == fact_id,
        Fact.tenant_id == principal.tenant_id,
        Fact.account_id == account.id,
        Fact.valid_to_ts.is_(None),
    ))
    if fact is None:
        raise HTTPException(status_code=404, detail="Memory not found")
    if account.owner_user_id != principal.user_id and principal.role != "ADMIN" and fact.user_id != principal.user_id:
        raise HTTPException(status_code=403, detail="You can archive only memory you added")
    fact.valid_to_ts = utc_now()
    await audit_event(
        db, user_id=principal.user_id, tenant_id=principal.tenant_id, role=principal.role,
        action="account.memory_archived", resource_id=fact.id,
    )
    await db.commit()
