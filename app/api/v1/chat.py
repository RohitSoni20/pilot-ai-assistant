from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal, get_principal
from app.db.session import get_db
from app.schemas.chat import ChatRequest
from app.services.chat_service import stream_chat_events

router = APIRouter(tags=["chat"])


@router.post("/chat/stream")
async def chat_stream(
    body: ChatRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    principal: Principal = Depends(get_principal),
):
    return StreamingResponse(
        stream_chat_events(db, principal, body, request),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )
