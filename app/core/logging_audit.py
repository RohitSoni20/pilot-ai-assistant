import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import settings

logger = logging.getLogger("pilot.audit")
_SECRET_RE = re.compile(r"(?i)(bearer\s+|api[_-]?key\s*[=:]\s*)[^\s,]+")


def _safe(value: Any) -> str:
    return _SECRET_RE.sub(r"\1[REDACTED]", str(value))[:1000]


def write_local_audit(payload: dict[str, Any]) -> None:
    if settings.app_env not in {"dev", "test"}:
        return
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    path = Path(settings.logs_dir) / f"audit_{settings.app_env}_{now:%Y-%m-%d}.txt"
    clean = {key: _safe(value) for key, value in payload.items()}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(clean, ensure_ascii=False, separators=(",", ":")) + "\n")


async def audit_event(
    db,
    *,
    user_id: str,
    tenant_id: str,
    role: str,
    action: str,
    resource_id: str | None,
    status: str = "success",
    client_ip: str | None = None,
    guardrail_flag: str | None = None,
    trace_id: str | None = None,
) -> None:
    from app.db.models import AuditEvent, new_id

    if trace_id is None:
        try:
            from opentelemetry import trace
            span_context = trace.get_current_span().get_span_context()
            trace_id = format(span_context.trace_id, "032x") if span_context.is_valid else None
        except Exception:
            trace_id = None
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "user_id": user_id,
        "tenant_id": tenant_id,
        "role": role,
        "action": action,
        "resource_id": resource_id or "",
        "status": status,
        "client_ip": client_ip or "",
        "guardrail_flag": guardrail_flag or "",
        "trace_id": trace_id or "",
    }
    write_local_audit(payload)
    logger.info("pilot_audit", extra={"audit": payload})
    db.add(AuditEvent(id=new_id(), **payload))
    await db.flush()
