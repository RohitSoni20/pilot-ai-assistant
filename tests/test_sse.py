import asyncio
import json

import httpx


def test_sse_chat_and_bootstrap_contract():
    async def scenario():
        from app.main import app

        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                headers = {"X-Dev-Token": "test-token", "Accept": "text/event-stream"}
                ready = await client.get("/api/v1/ready")
                assert ready.status_code == 200
                bootstrap = await client.get("/bootstrap", headers=headers)
                assert bootstrap.status_code == 200
                data = bootstrap.json()
                assert {item["id"] for item in data["accounts"]} >= {"acme", "contoso", "globex"}
                assert "s-acme-1" in data["messages"]

                response = await client.post(
                    "/api/v1/chat/stream",
                    headers=headers,
                    json={
                        "user_id": "forged-user-is-ignored",
                        "session_id": "s-acme-1",
                        "account_id": "acme",
                        "message": "Help me make a short renewal review plan.",
                        "ts": "2040-01-01T00:00:00Z",
                    },
                )
                assert response.status_code == 200
                frames = [line[6:] for line in response.text.splitlines() if line.startswith("data: ")]
                events = [json.loads(frame) for frame in frames]
                assert any(event.get("token") for event in events)
                final = events[-1]
                assert final["done"] is True
                assert final["input_tokens"] <= 8000
                assert final["sources"]

        # Lifespan shutdown disposes the API database engine and Azure clients.

    asyncio.run(scenario())
