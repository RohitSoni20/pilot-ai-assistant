from fastapi import APIRouter

router = APIRouter(prefix="/api/v2", tags=["v2"])


@router.get("/health")
async def v2_health():
    return {"status": "ok", "version": 2, "message": "Pilot API v2 placeholder"}
