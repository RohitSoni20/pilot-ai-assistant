from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal, get_principal
from app.db.models import Account, Conversation, ConversationPermission
from app.db.session import get_db


async def get_current_account(account_id: str, db: AsyncSession = Depends(get_db), principal: Principal = Depends(get_principal)) -> Account:
    account = await db.scalar(select(Account).where(
        Account.id == account_id, Account.tenant_id == principal.tenant_id,
        Account.deleted_ts.is_(None),
    ))
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    if not (principal.role in {"ADMIN", "ACCOUNT_MANAGER"} and account.owner_user_id == principal.user_id):
        shared = await db.scalar(select(ConversationPermission.id).join(
            Conversation, Conversation.id == ConversationPermission.conversation_id,
        ).where(
            Conversation.tenant_id == principal.tenant_id,
            Conversation.account_id == account.id,
            Conversation.archived_ts.is_(None),
            ConversationPermission.tenant_id == principal.tenant_id,
            ConversationPermission.user_id == principal.user_id,
            ConversationPermission.status == "approved",
        ))
        if shared is None:
            raise HTTPException(status_code=403, detail="Account access has not been assigned")
    return account
