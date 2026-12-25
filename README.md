# Pilot Backend

Standalone Python 3.11+ FastAPI backend for the Pilot account-management assistant. Keep this folder beside Social_hub_UI under the shared Projects parent. This package contains no frontend code.

## Run locally

From this folder in PowerShell:

    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    Copy-Item .env.example .env
    uvicorn app.main:app --reload

Open http://localhost:8000/docs. The default uses SQLite, FTS5 plus local NumPy vectors, deterministic mock streaming, and seeded Acme Corp, Contoso, and Globex data. The development token in .env.example is for local testing only.

Authenticated requests use X-Dev-Token: local-dev-token in dev or test. Optional headers X-Dev-User and X-Dev-Role let you test multiple managers and admins. The header is disabled in UAT and production; those environments require a Microsoft Entra bearer token.

The UI adapter paths are exposed at /bootstrap and /chat/stream. Versioned endpoints are under /api/v1. The UI uses a same-origin server proxy that adds the local dev token without exposing it to browser code. The backend also allows direct local requests from http://localhost:3000.

## Main endpoints

- GET /api/v1/health, GET /api/v1/ready, and compatibility GET /api/health
- GET /api/v1/auth/me
- GET/POST /api/v1/accounts and account contact CRUD
- GET/POST /api/v1/accounts/{account_id}/memories and DELETE /api/v1/accounts/{account_id}/memories/{fact_id}
- POST /api/v1/contacts/{contact_id}/ping-call
- POST /api/v1/contacts/{contact_id}/message-request
- POST /api/v1/conversations/{conversation_id}/participants/contact
- POST /api/v1/conversations/{conversation_id}/share-request
- POST /api/v1/conversations/{conversation_id}/share-approve
- DELETE /api/v1/conversations/{conversation_id}/share/{target_user_id}
- GET /api/v1/conversations/{conversation_id}/messages
- POST /api/v1/chat/stream and UI-compatible POST /chat/stream
- Admin-only GET /api/v1/admin/drift-metrics and GET /api/v1/admin/audit-events
- Future namespace: /api/v2/health

Share requests begin as pending. An account manager can request access for their own user ID; only the conversation owner or a tenant admin can approve or revoke it. Viewer permissions can read a thread. Editor permissions can read and continue the thread.

The chat stream accepts session_id, account_id, message, and caller-supplied ts. Its SSE frames are JSON data events with streamed token values and a final done, exact input_tokens, sources, abstained, and memory_updates payload. The request user_id is ignored; identity comes from Entra or the gated local token headers.

## Azure configuration

Configure settings in .env or the deployment environment:

- Entra: ENTRA_ISSUER, ENTRA_AUDIENCE, and ENTRA_JWKS_URL
- Azure OpenAI: endpoint, deployment, API version, and either managed identity or API key
- Azure AI Search: endpoint, index, credentials, AZURE_SEARCH_VECTOR_FIELD, and AZURE_SEARCH_DIMENSIONS
- Azure Content Safety Prompt Shields: endpoint and key
- Azure Monitor: connection string

The Azure AI Search index should include a key id, filterable tenant_id, user_id, account_id, conversation_id, searchable body, and a vector field named embedding with 192 dimensions by default. BM25 and vector results use Azure hybrid ranking with tenant/account/approved-user OData prefilters. Local FTS5 + NumPy remains available when Search is not configured.

For UAT/production, set APP_ENV=uat or prod, disable AUTO_CREATE_DB, configure Entra and Azure services, and run alembic upgrade head before deploying. Configure Azure OpenAI's ZDR/no-abuse-monitoring deployment policy in Azure; the application does not save provider prompts or completions. Store deployment secrets in Key Vault or managed identity.

## Offline assessment interface

    from pilot.assistant import Assistant

    assistant = Assistant("./data", {"max_input_tokens": 8000})
    session_id = assistant.start_session("manager-1", "acme", "2041-03-04T05:06:07Z")
    reply = assistant.chat(
        "manager-1", "acme", session_id,
        "Remember that Dana prefers a one-page summary.",
        "2041-03-04T05:07:00Z",
    )
    print(reply.text, reply.input_tokens)
    assistant.end_session(session_id, "2041-03-04T06:00:00Z")

The standalone assistant uses only local SQLite/FTS5 and NumPy, persists each chat, carries account memory across sessions for the same user, uses the provided timestamps, and caps the input budget at 8,000 tokens.

## Checks

Run the prompt-required checks with:

    python -m pytest -q

The included tests cover prompt injection, strict schema validation, RBAC, owner-approved sharing and revocation, SSE streaming, cross-account retrieval isolation, restart-persistent memory, caller timestamps, and the token cap.
