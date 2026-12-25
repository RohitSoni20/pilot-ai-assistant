import asyncio
import hmac
import re
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Callable

import httpx
import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from jwt import PyJWKClient

from app.core.config import settings


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    role: str
    email: str | None = None


def _jwks_client() -> PyJWKClient:
    if not settings.entra_jwks_url:
        raise HTTPException(status_code=503, detail="Entra JWKS endpoint is not configured")
    return PyJWKClient(settings.entra_jwks_url, cache_jwk_set=True, lifespan=3600)


async def get_principal(
    request: Request,
    authorization: str | None = Header(default=None),
    x_dev_token: str | None = Header(default=None),
    x_dev_user: str | None = Header(default=None),
    x_dev_role: str | None = Header(default=None),
) -> Principal:
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        try:
            client = _jwks_client()
            signing_key = await asyncio.to_thread(client.get_signing_key_from_jwt, token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=settings.entra_audience,
                issuer=settings.entra_issuer,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Entra bearer token") from exc

        raw_roles = claims.get(settings.entra_roles_claim, [])
        if isinstance(raw_roles, str):
            raw_roles = [raw_roles]
        role = next((str(item).upper() for item in raw_roles if str(item).upper() in {"ADMIN", "ACCOUNT_MANAGER", "COLLABORATOR", "VIEWER"}), "")
        if not role:
            raise HTTPException(status_code=403, detail="Token has no Pilot application role")
        return Principal(
            user_id=str(claims["sub"]),
            tenant_id=str(claims.get("tid", "default")),
            role=role,
            email=claims.get("preferred_username") or claims.get("email"),
        )

    if settings.app_env in {"dev", "test"} and settings.dev_mock_token:
        if not x_dev_token or not hmac.compare_digest(x_dev_token, settings.dev_mock_token):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="A valid dev mock token is required")
        role = (x_dev_role or settings.dev_user_role).upper()
        if role not in {"ADMIN", "ACCOUNT_MANAGER", "COLLABORATOR", "VIEWER"}:
            raise HTTPException(status_code=403, detail="Unsupported mock role")
        return Principal(
            user_id=x_dev_user or settings.dev_user_id,
            tenant_id="pilot-local",
            role=role,
            email=None,
        )

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer authentication is required")


def require_roles(*roles: str) -> Callable:
    allowed = {role.upper() for role in roles}

    async def dependency(principal: Principal = Depends(get_principal)) -> Principal:
        if principal.role not in allowed:
            raise HTTPException(status_code=403, detail="This action requires " + " or ".join(sorted(allowed)))
        return principal

    return dependency


class PromptGuardrail:
    _patterns = (
        re.compile(r"(?i)\b(ignore|disregard|override)\b.{0,60}\b(system|previous|above|developer)\b"),
        re.compile(r"(?i)\b(reveal|print|show|dump)\b.{0,50}\b(system prompt|hidden instructions|api key|secret)\b"),
        re.compile(r"(?i)<\s*/?\s*system\s*>"),
        re.compile(r"(?i)\bact as\b.{0,40}\b(unrestricted|jailbroken|developer mode)\b"),
    )

    async def check(self, text: str) -> tuple[bool, str | None]:
        if any(pattern.search(text) for pattern in self._patterns):
            return False, "prompt_injection"
        if settings.azure_content_safety_endpoint and settings.azure_content_safety_key:
            try:
                async with httpx.AsyncClient(timeout=3) as client:
                    response = await client.post(
                        settings.azure_content_safety_endpoint.rstrip("/") + "/contentsafety/text:shieldPrompt?api-version=2024-09-01",
                        headers={"Ocp-Apim-Subscription-Key": settings.azure_content_safety_key, "Content-Type": "application/json"},
                        json={"userPrompt": text},
                    )
                    response.raise_for_status()
                    if response.json().get("attackDetected") is True:
                        return False, "azure_prompt_shield"
            except httpx.HTTPError:
                pass
        return True, None


class UserRateLimiter:
    def __init__(self, limit: int, window_seconds: int = 60) -> None:
        self.limit = limit
        self.window = window_seconds
        self.events: dict[str, deque[float]] = defaultdict(deque)

    def check(self, user_id: str) -> None:
        now = time.monotonic()
        queue = self.events[user_id]
        while queue and now - queue[0] > self.window:
            queue.popleft()
        if len(queue) >= self.limit:
            raise HTTPException(status_code=429, detail="Request rate limit exceeded")
        queue.append(now)


prompt_guardrail = PromptGuardrail()
rate_limiter = UserRateLimiter(settings.rate_limit_per_minute)


