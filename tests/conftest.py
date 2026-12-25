import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DEV_MOCK_TOKEN", "test-token")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./data/test-pilot-crud.db")
os.environ.setdefault("AUTO_CREATE_DB", "true")

