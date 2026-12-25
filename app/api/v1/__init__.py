from fastapi import APIRouter

from app.api.v1 import accounts, admin, auth, chat, contacts, conversations, health

router = APIRouter()
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(accounts.router)
router.include_router(contacts.router)
router.include_router(conversations.router)
router.include_router(chat.router)
router.include_router(admin.router)
