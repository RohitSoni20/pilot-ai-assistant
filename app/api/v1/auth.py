from fastapi import APIRouter, Depends

from app.core.security import Principal, get_principal

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me")
async def me(principal: Principal = Depends(get_principal)):
    return {"user_id": principal.user_id, "tenant_id": principal.tenant_id, "role": principal.role, "email": principal.email}
