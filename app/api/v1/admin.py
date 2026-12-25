from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal, require_roles
from app.db.models import AuditEvent
from app.db.session import get_db
from app.services.drift_monitor import snapshot

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/drift")
@router.get("/drift-metrics")
async def drift_metrics(principal: Principal = Depends(require_roles("ADMIN"))):
    return snapshot()


@router.get("/audit-events")
async def audit_events(
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    principal: Principal = Depends(require_roles("ADMIN")),
):
    rows = (await db.execute(select(AuditEvent).where(
        AuditEvent.tenant_id == principal.tenant_id,
    ).order_by(AuditEvent.timestamp.desc()).limit(limit))).scalars().all()
    return [{
        "timestamp": row.timestamp, "user_id": row.user_id, "tenant_id": row.tenant_id,
        "role": row.role, "action": row.action, "resource_id": row.resource_id,
        "status": row.status, "client_ip": row.client_ip,
        "guardrail_flag": row.guardrail_flag, "trace_id": row.trace_id,
    } for row in rows]
