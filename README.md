# Pilot client workspace

A warm, client-scoped account management workspace connected to the sibling FastAPI application in `../backend`.

## Run locally

Use Node.js 22+ and Python 3.11+.

1. In `../backend`, copy `.env.example` to `.env`, install `requirements.txt`, then run `uvicorn app.main:app --reload`.
2. In this folder, copy `.env.example` to `.env.local`, install the Node dependencies, then run `npm run dev`.
3. Open `http://localhost:3000`. The API health badge shows whether the backend is connected.

The local backend uses SQLite, seeded Acme Corp, Contoso, and Globex data, and deterministic mock responses when Azure OpenAI is not configured. Conversations, memory changes, contact actions, and sharing are saved by the backend. Mock UI mode remains available with `NEXT_PUBLIC_API_MODE=mock`.

## Environments

The browser calls the same-origin `/api/backend` proxy. The proxy forwards requests and streams to `PILOT_BACKEND_URL`; the local development token stays in the server environment and is never exposed in `NEXT_PUBLIC_` variables. Set `NEXT_PUBLIC_APP_ENV` to `dev`, `test`, `uat`, or `prod`. Entra bearer tokens are forwarded when configured for UAT or production.

## Backend and Azure

Bootstrap and conversation streaming use `/bootstrap` and `/chat/stream`. The UI also connects accounts, conversation permissions, contacts, and account memory to `/api/v1`. `GET /api/health` reports backend availability. Azure OpenAI and Azure AI Search are configured on the FastAPI side; without cloud credentials, the local backend uses its mock response provider and SQLite/FTS5 retrieval.
