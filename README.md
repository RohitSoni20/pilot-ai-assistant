  
# Pilot AI Assistant

**Pilot** is an enterprise-ready AI chat assistant for B2B account managers that replaces stateless, single-session LLM calls with **persistent client-isolated memory, hybrid BM25 + vector RAG, deterministic 8,000-token context budgeting, and epistemic abstention guardrails**[cite: 1].

It ships in two coordinated modes inside one monorepo:
1. **Standalone Local Harness (`pilot/assistant.py`)** — Zero external database dependencies, using SQLite + FTS5 + local vector storage under `data_dir`, built strictly to the assessment interface contract for reproducible LLM-as-judge evaluations[cite: 1].
2. **Full-Stack Enterprise Platform (`frontend/` + `backend/`)** — Responsive Next.js streaming workspace paired with a Python 3.11+ FastAPI backend, Microsoft Entra ID RBAC, Azure OpenAI (ZDR), Azure AI Search, PostgreSQL, and Azure Monitor observability.

---

## Table of Contents
1. [The Problem Pilot Solves](#the-problem-pilot-solves)
2. [Architecture Overview](#architecture-overview)
3. [Token Budget Allocation (Hard 8,000 Limit)](#token-budget-allocation-hard-8000-limit)
4. [Security, Isolation & Observability](#security-isolation--observability)
5. [Repository Structure](#repository-structure)
6. [Quickstart — Local Evaluation Harness](#quickstart--local-evaluation-harness)
7. [Quickstart — Full-Stack App (Frontend + Backend)](#quickstart--full-stack-app-frontend--backend)
8. [Running Evaluations & Benchmarks](#running-evaluations--benchmarks)
9. [Environment Configuration](#environment-configuration)
10. [API Endpoints (v1)](#api-endpoints-v1)
11. [Total API Spend & Notes](#total-api-spend--notes)

---

## The Problem Pilot Solves

Account managers handle 5 to 15 client accounts across short, frequent sessions over weeks and months[cite: 1]. The original Pilot (a single LLM call with a system prompt and the current session messages) degraded as usage grew[cite: 1]:

| User Complaint | Root Cause | How Pilot v2 Fixes It |
| :--- | :--- | :--- |
| Forgets standing preferences across days (e.g., *1-page summaries for Acme's CFO*) | No cross-session persistence | Write-through **Structured Account Card** in SQL (`facts_and_preferences`) loaded deterministically by `account_id` |
| Daily re-explaining of "who is who" | No entity/stakeholder schema | Dedicated `contacts` table with role, preferences, and temporal validity (`valid_from_ts` / `valid_to_ts`) |
| Pasting old chats gets slow, expensive, and mixes details | Unstructured context stuffing & "lost in the middle" | Turn-level chunking + **Hybrid BM25 + Vector RRF** retrieving only the top 5–6 relevant snippets |
| Ignores morning call notes after a busy day | Sliding-window eviction | Immediate write-through indexing on every `chat()` turn (never waits for `end_session`) |
| Mentions a contact from the wrong client | No tenant/account metadata pre-filtering | Mandatory pre-filtering on `user_id` and `account_id` **before** vector/keyword scoring |
| Confidently invents unrecorded dates/facts | No abstention instruction or grounding check | Explicit **abstention guardrail** triggered when Account Card + RAG return no supporting evidence[cite: 1] |

---

## Architecture Overview

Pilot uses a **3-Tier Hybrid Memory Architecture** rather than relying solely on a vector database:
```markdown

                        ┌────────────────────────────────────┐
                        │   Next.js Streaming UI (SSE)       │
                        │   Warm Editorial Theme (#AD8B73)   │
                        │   Pinned Composer · Memory Drawer  │
                        └─────────────────┬──────────────────┘
                                          │ HTTPS / SSE (JWT)
                        ┌─────────────────▼──────────────────┐
                        │   FastAPI Backend (Python 3.11+)   │
                        │   RBAC · Prompt Shields · Tracing  │
                        └─────────────────┬──────────────────┘
                                          │
          ┌───────────────────────────────┼───────────────────────────────┐
          │                               │                               │
┌─────────▼──────────┐        ┌───────────▼───────────┐       ┌───────────▼──────────┐
│  Tier 1: Structured│        │  Tier 2: Episodic RAG │       │  Tier 3: Working     │
│  Account State     │        │  (Hybrid Search)      │       │  Session Buffer      │
│  PostgreSQL /      │        │  Azure AI Search /    │       │  Last N turns of     │
│  SQLite Tables     │        │  SQLite FTS5 + Vector │       │  current session     │
│  - accounts        │        │  - Metadata pre-filter│       │                      │
│  - contacts        │        │  - BM25 + Cosine RRF  │       │                      │
│  - preferences     │        │  - Reranking          │       │                      │
└────────────────────┘        └───────────────────────┘       └──────────────────────┘
```

### Write Path (Synchronous on every `chat()` turn)
1. Store raw message immutably in `messages` using the supplied `ts` (never the system clock)[cite: 1].
2. Run a structured-output helper call (Pydantic schema) to extract `{accounts_mentioned, contacts_upserted, preferences_upserted, facts_extracted, superseding_previous}`.
3. Upsert structured entities into Tier 1 (closing `valid_to_ts` on superseded facts rather than deleting history).
4. Index the turn-level chunk (with metadata header `[Account | Date | Session]`) into both lexical (FTS5/BM25) and dense vector stores.

### Read Path (Foreground Reply Call)
1. Resolve active `user_id` and target `account_id`(s) via fast alias matching (with lightweight LLM fallback).
2. Fetch the deterministic **Account Card** (contacts + active preferences) from Tier 1.
3. Run pre-filtered **Hybrid Search** (`BM25 + dense vector`) fused via **Reciprocal Rank Fusion (RRF)**:
   $$\text{RRF}(d) = \frac{1}{k + \text{rank}_{\text{BM25}}(d)} + \frac{1}{k + \text{rank}_{\text{vec}}(d)}$$
4. Assemble the prompt inside the hard 8,000-token ceiling using `tiktoken`[cite: 1].
5. Generate the grounded reply with explicit abstention instructions if no supporting evidence exists.

---

## Token Budget Allocation (Hard 8,000 Limit)

Every user-facing `chat()` call strictly enforces `input_tokens <= 8,000`[cite: 1]:

| Slice | Target Allocation | Purpose |
| :--- | :---: | :--- |
| System Prompt & Grounding Rules | ~500 tokens | Role, formatting, abstention policy |
| Active Account Card (SQL) | ~800 tokens | Stakeholder roster & standing preferences |
| Retrieved Episodic Snippets (RAG) | ~1,800 tokens | Top reranked cross-session call notes |
| Current Session Recent Turns | ~1,200 tokens | Immediate conversational continuity |
| Current User Message | ~500 tokens | Incoming query or call log |
| **Typical Call Total** | **~2,500–4,800 tokens** | Leaves headroom while keeping latency and cost low |

---

## Security, Isolation & Observability

* **Authentication & RBAC:** Microsoft Entra ID (Azure AD) JWT validation with cached JWKS. Role guards enforce `ADMIN`, `ACCOUNT_MANAGER`, and `COLLABORATOR`/`VIEWER` access across all endpoints.
* **Shared Conversations:** Owner/Admin approval workflow (`conversation_permissions` table) lets a second account manager join and continue an existing thread only after explicit grant.
* **Zero Data Retention (ZDR):** Azure OpenAI requests use Managed Identity (`DefaultAzureCredential`) and ZDR-compliant deployment settings with PII stripping before embedding.
* **Prompt-Injection & SQLi Protection:** Retrieved notes are wrapped in `<untrusted_context>` XML delimiters, screened via input guardrails (Azure AI Content Safety Prompt Shields adapter + regex heuristics), and validated with strict Pydantic v2 schemas. Database access uses parameterized ORM queries.
* **Observability & Audit Logs:**
  * **Production/UAT:** OpenTelemetry + Azure Monitor (`trace_id`, TTFT, latency, token breakdown, retrieval scores, abstention rate).
  * **Dev/Test:** Append-only human-readable audit logs written to `logs/audit_{env}_{YYYY-MM-DD}.txt` and local `<data_dir>/traces.jsonl`.
* **Data-Drift Monitoring:** Tracks rolling retrieval cosine similarity scores, abstention rates, and guardrail trigger counts via `GET /api/v1/admin/drift-metrics`.

---

## Repository Structure

```text
pilot-ai-assistant/
├── pilot/
│   └── assistant.py          # Standalone local interface contract (Reply, Assistant)
├── eval/
│   ├── scenarios/            # 3 provided samples + custom & weakness scenarios (.jsonl)
│   └── run_eval.py           # Reproducible baseline vs. Pilot v2 LLM-as-judge runner
├── backend/
│   ├── app/
│   │   ├── main.py           # FastAPI app factory, CORS, security headers
│   │   ├── core/             # config.py, security.py, logging_audit.py, telemetry.py
│   │   ├── db/               # session.py, models.py, vector_store.py
│   │   ├── schemas/          # Pydantic v2 contracts & SSE schemas
│   │   ├── services/         # llm, rag, memory, contact_action, sharing, drift_monitor
│   │   └── api/              # v1/ (live routes) & v2/ (future stub)
│   ├── alembic/              # Database migrations
│   ├── tests/                # pytest suite (RBAC, SQLi, injection, token budget, SSE)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/              # Next.js App Router, globals.css (#AD8B73/#CEAB93/#E3CAA5/#FFFBE9)
│   │   ├── components/       # ClientSwitcher, ChatCanvas, MemoryDrawer, TokenBudgetMeter
│   │   ├── lib/              # API adapters (mockClient / pilotClient), config, telemetry
│   │   └── types/            # Shared TypeScript interfaces
│   ├── Dockerfile
│   └── package.json
├── DECISIONS.md              # Architecture diagnosis, trade-offs, assumptions & midday update
├── requirements.txt          # Root dependencies for the local assessment harness
└── README.md
```

---

## Quickstart — Local Evaluation Harness

**Prerequisites:** Python 3.11+[cite: 1]

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 2. Install root dependencies
pip install -r requirements.txt

# 3. Export your API key (never hardcoded)
export LLM_API_KEY="your-provider-api-key"

# 4. Run the standalone interface contract check
python -c "
from datetime import datetime
from pilot.assistant import Assistant

bot = Assistant(data_dir='./tmp_data', config={'model': 'gpt-4o-mini', 'api_key_env': 'LLM_API_KEY'})
bot.start_session('u1', 's01', datetime.fromisoformat('2026-03-02T09:10:00'))
reply = bot.chat('u1', 's01', 'Acme CFO Dana Ruiz wants 1-page summaries only.', datetime.fromisoformat('2026-03-02T09:11:00'))
print(reply.text, f'(tokens={reply.input_tokens})')
"
```

---

## Quickstart — Full-Stack App (Frontend + Backend)

### 1. Start the Backend (FastAPI)
```bash
cd backend
cp .env.example .env.development
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
API docs are available at `http://localhost:8000/docs`. Health check: `GET /api/v1/health`.

### 2. Start the Frontend (Next.js)
```bash
cd frontend
cp .env.example .env.development
npm install
npm run dev
```
Open `http://localhost:3000`.
* Set `NEXT_PUBLIC_API_MODE=mock` to run standalone with pre-seeded B2B accounts (*Acme Corp*, *Contoso*, *Globex*).
* Set `NEXT_PUBLIC_API_MODE=live` and `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` to connect to the FastAPI streaming backend.

---

## Running Evaluations & Benchmarks

Run both the **Baseline** (recency-only, 8,000-token window) and **Pilot v2** across all provided and custom scenarios with a fixed seed[cite: 1]:

```bash
python eval/run_eval.py --seed 42
```

This outputs:
* Per-scenario pass/fail grades from the LLM judge against `expect.should` and `expect.should_not`
* Cross-account leakage count (target: `0`)
* Abstention accuracy on unrecorded facts
* Foreground `input_tokens`, background helper tokens, total USD cost, and median (P50) latency
* Hard regression assertions (`reply.input_tokens <= 8000` on every call)[cite: 1]

> *Note: Replace this section with the exact generated JSON/Markdown table from your final `run_eval.py --seed 42` run before submission.*

---

## Environment Configuration

Both `backend/` and `frontend/` support isolated stages (`dev`, `test`, `uat`, `prod`) via `.env.*` files validated on startup:

### Key Backend Variables (`backend/.env.example`)
* `APP_ENV`: `dev` | `test` | `uat` | `prod`
* `ENABLE_LOCAL_TXT_AUDIT`: `true` in `dev`/`test`, `false` in `uat`/`prod`
* `DATABASE_URL`: PostgreSQL async URL in Azure (or `sqlite+aiosqlite:///...` locally)
* `AZURE_OPENAI_ENDPOINT` / `AZURE_OPENAI_DEPLOYMENT`
* `AZURE_SEARCH_ENDPOINT` / `AZURE_SEARCH_INDEX`
* `AZURE_TENANT_ID` / `AZURE_CLIENT_ID`
* `APPLICATIONINSIGHTS_CONNECTION_STRING`

### Key Frontend Variables (`frontend/.env.example`)
* `NEXT_PUBLIC_APP_ENV`: `dev` | `test` | `uat` | `prod`
* `NEXT_PUBLIC_API_MODE`: `mock` | `live`
* `NEXT_PUBLIC_API_BASE_URL`
* `NEXT_PUBLIC_TOKEN_BUDGET_LIMIT`: `8000`
* `NEXT_PUBLIC_AUTH_PROVIDER`: `none` | `entra_id`

---

## API Endpoints (v1)

| Method | Path | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/chat/stream` | SSE token-by-token streaming reply with `input_tokens`, citations, and abstention flags |
| `GET` | `/api/v1/accounts` | List accounts assigned to the authenticated manager |
| `GET` | `/api/v1/accounts/{id}/memory` | Fetch structured Account Card (contacts + pinned preferences) |
| `POST` | `/api/v1/contacts/{id}/ping-call` | Log a call-ping request for a key contact |
| `POST` | `/api/v1/contacts/{id}/message-request` | Queue a preference-aware outreach message request |
| `POST` | `/api/v1/conversations/{id}/participants/contact` | Add a key contact as a referenced participant |
| `POST` | `/api/v1/conversations/{id}/share-request` | Request access to collaborate on another manager's thread |
| `POST` | `/api/v1/conversations/{id}/share-approve` | Approve collaboration access (`owner` or `ADMIN` only) |
| `GET` | `/api/v1/admin/drift-metrics` | Retrieval score, abstention, and guardrail drift dashboard (`ADMIN` only) |
| `GET` | `/api/v1/health` | Liveness / readiness probe for Azure load balancers |

---

