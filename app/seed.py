from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.config import settings
from app.db.models import Account, Contact, Conversation, Fact, Message, User, new_id
from app.db.session import SessionLocal
from app.services.vector_store import azure_search, local_search


async def seed_demo_data() -> None:
    if settings.app_env not in {"dev", "test"}:
        return
    tenant_id = "pilot-local"
    async with SessionLocal() as db:
        existing = await db.scalar(select(Account.id).where(
            Account.tenant_id == tenant_id, Account.id == "acme",
        ))
        if existing:
            return
        now = datetime.now(timezone.utc)
        db.add(User(
            id="demo-user", tenant_id=tenant_id, email="manager@example.test",
            role="ACCOUNT_MANAGER", display_name="Rohit",
        ))
        accounts = [
            Account(id="acme", tenant_id=tenant_id, owner_user_id="demo-user", name="Acme Corp",
                    industry="Enterprise software", renewal_date=now + timedelta(days=94), health="On track"),
            Account(id="contoso", tenant_id=tenant_id, owner_user_id="demo-user", name="Contoso",
                    industry="Retail & distribution", renewal_date=now + timedelta(days=41), health="Needs attention"),
            Account(id="globex", tenant_id=tenant_id, owner_user_id="demo-user", name="Globex",
                    industry="Manufacturing", renewal_date=now + timedelta(days=126), health="On track"),
        ]
        db.add_all(accounts)
        contact_specs = [
            ("dana", "acme", "Dana Brooks", "VP, Operations", "Prefers the recommendation before supporting detail."),
            ("marcus", "acme", "Marcus Lee", "Program Director", "Wants clear owners and dates after each working session."),
            ("sophie", "contoso", "Sophie Chen", "Customer Experience Lead", "Start with customer impact and adoption."),
            ("priya", "contoso", "Priya Shah", "Procurement", "Needs written pricing before the next review."),
            ("elena", "globex", "Elena Ruiz", "Operations Director", "Keep facility readiness and downtime risks visible."),
        ]
        contacts = [Contact(
            id=item[0], tenant_id=tenant_id, account_id=item[1], name=item[2], role=item[3],
            preference=item[4], email=None, phone=None,
        ) for item in contact_specs]
        db.add_all(contacts)
        sessions = [
            ("s-acme-1", "acme", "Renewal conversation prep", "Good morning. I have Acme Corp’s context ready for your renewal review.", "Good morning. I have Acme Corp’s context ready for your renewal review.", "a1"),
            ("s-acme-2", "acme", "Q4 operations follow-up", "Your last call notes are ready to continue.", "Your last call notes are ready to continue.", "a2"),
            ("s-acme-3", "acme", "Executive account review", "The account is on track. The renewal review is planned for March 23, 2027.", "The account is on track. The renewal review is planned for March 23, 2027.", "a3"),
            ("s-contoso-1", "contoso", "Store rollout planning", "Ready to plan the Contoso store rollout. Sophie’s preference is to start with customer impact.", "Ready to plan the Contoso store rollout. Sophie’s preference is to start with customer impact.", "c1"),
            ("s-contoso-2", "contoso", "Procurement next steps", "Procurement requested a written pricing breakdown before its review.", "Procurement requested a written pricing breakdown before its review.", "c2"),
            ("s-globex-1", "globex", "Implementation checkpoint", "The current implementation covers two facilities. I’ll keep readiness and downtime risks visible.", "The current implementation covers two facilities. I’ll keep readiness and downtime risks visible.", "g1"),
        ]
        convs = []
        for session_id, account_id, title, first, assistant_text, fact_id in sessions:
            convs.append(Conversation(
                id=session_id, tenant_id=tenant_id, account_id=account_id, owner_user_id="demo-user",
                title=title, created_ts=now, updated_ts=now,
            ))
        db.add_all(convs)
        fact_specs = [
            ("a1", "acme", "Dana wants the renewal recommendation before supporting detail.", "preference"),
            ("a2", "acme", "Marcus asked for owners and dates after each working session.", "preference"),
            ("a3", "acme", "The renewal review is planned for March 23, 2027.", "account_detail"),
            ("a4", "acme", "No confirmed pilot start date is in the account notes.", "account_detail"),
            ("c1", "contoso", "Sophie is measuring adoption through customer experience.", "preference"),
            ("c2", "contoso", "Procurement needs written pricing before the next review.", "account_detail"),
            ("g1", "globex", "The current implementation covers two facilities.", "account_detail"),
            ("g2", "globex", "Flag plant downtime and integration dependencies in the agenda.", "account_detail"),
        ]
        facts = [Fact(
            id=item[0], tenant_id=tenant_id, user_id="demo-user", account_id=item[1],
            conversation_id=None, text=item[2], category=item[3], confidence=1.0,
            valid_from_ts=now, metadata_json={"seeded": True},
        ) for item in fact_specs]
        db.add_all(facts)
        await db.flush()
        for session_id, account_id, title, first, assistant_text, fact_id in sessions:
            db.add(Message(
                id=new_id(), tenant_id=tenant_id, account_id=account_id, conversation_id=session_id,
                user_id="demo-user", role="assistant", content=assistant_text, created_ts=now,
                sources_json=[{"label": "Account memory", "fact_id": fact_id}], abstained=False,
            ))
        await db.commit()
        for fact in facts:
            await __import__("asyncio").to_thread(local_search.index_fact, fact)
            await azure_search.index_fact(fact)

