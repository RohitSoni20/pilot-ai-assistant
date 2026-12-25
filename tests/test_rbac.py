import asyncio

import pytest
from fastapi import HTTPException

from app.core.security import Principal, require_roles


def test_admin_dependency_blocks_account_manager():
    guard = require_roles("ADMIN")
    manager = Principal("manager", "tenant", "ACCOUNT_MANAGER")
    admin = Principal("admin", "tenant", "ADMIN")

    async def scenario():
        with pytest.raises(HTTPException) as error:
            await guard(manager)
        assert error.value.status_code == 403
        assert await guard(admin) == admin

    asyncio.run(scenario())
