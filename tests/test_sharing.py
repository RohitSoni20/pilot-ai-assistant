import asyncio

from app.core.security import Principal
from app.db.models import Account, Base, Conversation
from app.db.session import SessionLocal, engine
from app.services.sharing_service import can_read_conversation, can_write_conversation, decide_share, request_share


def test_conversation_access_requires_owner_approval():
    async def scenario():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        owner = Principal("owner", "tenant", "ACCOUNT_MANAGER")
        other = Principal("other", "tenant", "ACCOUNT_MANAGER")
        async with SessionLocal() as db:
            db.add(Account(id="account", tenant_id="tenant", owner_user_id="owner", name="Client"))
            conversation = Conversation(id="thread", tenant_id="tenant", account_id="account", owner_user_id="owner", title="Review")
            db.add(conversation)
            await db.flush()
            permission = await request_share(db, owner, conversation, "other", "editor")
            assert not await can_read_conversation(db, other, conversation)
            await decide_share(db, owner, permission, "approved")
            assert await can_read_conversation(db, other, conversation)
            assert await can_write_conversation(db, other, conversation)
            permission.status = "revoked"
            assert not await can_read_conversation(db, other, conversation)
            await db.rollback()
        await engine.dispose()
    asyncio.run(scenario())
