import asyncio

import httpx


def test_account_owner_can_read_update_and_soft_delete():
    async def scenario():
        from app.db.models import Base
        from app.db.session import create_schema, engine
        from app.main import app
        from app.seed import seed_demo_data

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await create_schema()
        await seed_demo_data()
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers = {"X-Dev-Token": "test-token", "X-Dev-User": "demo-user", "X-Dev-Role": "ACCOUNT_MANAGER"}
            created = await client.post("/api/v1/accounts", headers=headers, json={"id": "crud-account", "name": "CRUD account"})
            assert created.status_code == 201
            read = await client.get("/api/v1/accounts/crud-account", headers=headers)
            assert read.status_code == 200
            patched = await client.patch("/api/v1/accounts/crud-account", headers=headers, json={"health": "Needs attention"})
            assert patched.status_code == 200
            assert patched.json()["health"] == "Needs attention"
            deleted = await client.delete("/api/v1/accounts/crud-account", headers=headers)
            assert deleted.status_code == 204
            hidden = await client.get("/api/v1/accounts/crud-account", headers=headers)
            assert hidden.status_code == 404
        await engine.dispose()

    asyncio.run(scenario())

