from __future__ import annotations

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Fact
from app.services.vector_store import azure_search, local_search


async def retrieve_context(db: AsyncSession, *, tenant_id: str, user_id: str, account_id: str, conversation_id: str, query: str, limit: int = 8, authorized_user_ids: list[str] | None = None) -> list[dict]:
    authorized_users = list(dict.fromkeys(authorized_user_ids or [user_id]))
    ranked = await azure_search.search(
        tenant_id=tenant_id, user_id=user_id, user_ids=authorized_users,
        account_id=account_id, conversation_id=conversation_id, query=query, limit=limit,
    )
    if ranked:
        scores = {fact_id: score for fact_id, score, _ in ranked}
    else:
        ranked_local = await asyncio.to_thread(
            local_search.search, tenant_id=tenant_id, user_id=user_id, user_ids=authorized_users,
            account_id=account_id, conversation_id=conversation_id, query=query, limit=limit,
        )
        scores = {fact_id: score for fact_id, score in ranked_local}
    if not scores:
        return []
    facts = (await db.execute(select(Fact).where(
        Fact.id.in_(scores.keys()), Fact.tenant_id == tenant_id,
        Fact.user_id.in_(authorized_users), Fact.account_id == account_id,
        Fact.valid_to_ts.is_(None),
    ))).scalars().all()
    rank_order = {fact_id: rank for rank, fact_id in enumerate(scores)}
    items = sorted(
        facts,
        key=lambda fact: 0.65 / (1 + rank_order[fact.id]) + 0.35 * scores.get(fact.id, 0.0),
        reverse=True,
    )
    return [
        {"id": fact.id, "text": fact.text, "category": fact.category, "score": scores[fact.id]}
        for fact in items if scores.get(fact.id, 0.0) >= settings.retrieval_score_threshold
    ][:limit]
