import asyncio
import json

import httpx


def test_collaborator_can_request_approved_conversation_continuation():
    async def scenario():
        from app.db.session import create_schema, engine
        from app.main import app
        from app.seed import seed_demo_data

        await create_schema()
        await seed_demo_data()
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            owner_headers = {"X-Dev-Token": "test-token", "X-Dev-User": "demo-user", "X-Dev-Role": "ACCOUNT_MANAGER"}
            collaborator_headers = {"X-Dev-Token": "test-token", "X-Dev-User": "manager-approval-test", "X-Dev-Role": "COLLABORATOR"}

            denied = await client.get("/api/v1/conversations/s-acme-1", headers=collaborator_headers)
            assert denied.status_code == 403

            request = await client.post(
                "/api/v1/conversations/s-acme-1/share-request",
                headers=collaborator_headers,
                json={"target_user_id": "manager-approval-test", "role": "editor"},
            )
            assert request.status_code == 201
            permission_id = request.json()["id"]
            assert request.json()["status"] == "pending"

            approved = await client.post(
                "/api/v1/conversations/s-acme-1/share-approve",
                headers=owner_headers,
                json={"permission_id": permission_id},
            )
            assert approved.status_code == 200
            assert approved.json()["status"] == "approved"

            visible = await client.get("/bootstrap", headers=collaborator_headers)
            assert visible.status_code == 200
            assert any(item["id"] == "acme" for item in visible.json()["accounts"])
            conversation = await client.get("/api/v1/conversations/s-acme-1", headers=collaborator_headers)
            assert conversation.status_code == 200

            streamed = await client.post(
                "/api/v1/chat/stream",
                headers=collaborator_headers,
                json={
                    "user_id": "untrusted-body-user",
                    "session_id": "s-acme-1",
                    "account_id": "acme",
                    "message": "What renewal date did the account owner record?",
                    "ts": "2040-01-01T01:00:00Z",
                },
            )
            assert streamed.status_code == 200
            events = [json.loads(line[6:]) for line in streamed.text.splitlines() if line.startswith("data: ")]
            assert events[-1]["done"] is True
            assert events[-1]["sources"]
            messages = await client.get("/api/v1/conversations/s-acme-1/messages", headers=collaborator_headers)
            assert messages.status_code == 200
            assert any(row["role"] == "user" and row["user_id"] == "manager-approval-test" for row in messages.json())

            revoked = await client.delete(
                "/api/v1/conversations/s-acme-1/share/manager-approval-test",
                headers=owner_headers,
            )
            assert revoked.status_code == 200
            assert revoked.json()["status"] == "revoked"
            denied_again = await client.get("/api/v1/conversations/s-acme-1", headers=collaborator_headers)
            assert denied_again.status_code == 403
        await engine.dispose()

    asyncio.run(scenario())
