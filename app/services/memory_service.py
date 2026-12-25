from __future__ import annotations

from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Fact
from app.services.vector_store import azure_search, local_search


def extract_explicit_memory(text: str) -> tuple[str, str] | None:
    clean = text.strip()
    prefixes = ("remember that ", "remember ", "we learned that ", "note that ")
    lowered = clean.lower()
    for prefix in prefixes:
        if lowered.startswith(prefix):
            value = clean[len(prefix):].strip().rstrip(".")
            if len(value) >= 8:
                return value, "preference" if any(term in value.lower() for term in ("prefer", "likes", "avoid", "always")) else "account_detail"
    return None


async def save_explicit_memory(db: AsyncSession, *, tenant_id: str, user_id: str, account_id: str, conversation_id: str, message_id: str, text: str, ts: datetime) -> Fact | None:
    extracted = extract_explicit_memory(text)
    if not extracted:
        return None
    body, category = extracted
    current = (await db.execute(select(Fact).where(
        Fact.tenant_id == tenant_id, Fact.user_id == user_id, Fact.account_id == account_id,
        Fact.category == category, Fact.valid_to_ts.is_(None),
    ))).scalars().all()
    for fact in current:
        if fact.text.lower() == body.lower():
            return fact
        fact.valid_to_ts = ts
    fact = Fact(
        tenant_id=tenant_id, user_id=user_id, account_id=account_id, conversation_id=conversation_id,
        text=body, category=category, confidence=1.0, source_msg_id=message_id,
        valid_from_ts=ts, metadata_json={"explicit": True},
    )
    db.add(fact)
    await db.flush()
    await __import__("asyncio").to_thread(local_search.index_fact, fact)
    await azure_search.index_fact(fact)
    return fact

