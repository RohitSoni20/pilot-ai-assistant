from __future__ import annotations

import hashlib
import re
import sqlite3
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import settings

_TOKEN = re.compile(r"[a-zA-Z0-9']+")
_EMAIL = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
_PHONE = re.compile(r"(?<!\w)(?:\+?\d[\d(). -]{7,}\d)(?!\w)")


def redact_for_embedding(text: str) -> str:
    return _PHONE.sub(" [PHONE] ", _EMAIL.sub(" [EMAIL] ", text))


def _terms(text: str) -> list[str]:
    return [word.lower() for word in _TOKEN.findall(text) if len(word) > 1]


def vectorize(text: str, dimensions: int = 192) -> np.ndarray:
    vector = np.zeros(dimensions, dtype=np.float32)
    for term in _terms(redact_for_embedding(text)):
        digest = hashlib.sha256(term.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        vector[index] += 1.0 if digest[4] % 2 else -1.0
    norm = float(np.linalg.norm(vector))
    return vector / norm if norm else vector


class LocalSearchStore:
    """SQLite FTS5 index and local hashed-vector reranking."""

    def __init__(self, data_dir: Path | None = None):
        folder = data_dir or settings.data_dir
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / "retrieval.db"
        self.ensure()

    def ensure(self) -> None:
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS facts_fts USING fts5("
                "fact_id UNINDEXED, tenant_id UNINDEXED, user_id UNINDEXED, "
                "account_id UNINDEXED, conversation_id UNINDEXED, body, tokenize='unicode61')"
            )
            connection.execute("CREATE TABLE IF NOT EXISTS facts_vectors (fact_id TEXT PRIMARY KEY, vector BLOB NOT NULL)")

    def index_fact(self, fact: Any) -> None:
        vector = vectorize(fact.text)
        with sqlite3.connect(self.path) as connection:
            connection.execute("DELETE FROM facts_fts WHERE fact_id = ?", (fact.id,))
            connection.execute(
                "INSERT INTO facts_fts(fact_id, tenant_id, user_id, account_id, conversation_id, body) VALUES (?, ?, ?, ?, ?, ?)",
                (fact.id, fact.tenant_id, fact.user_id, fact.account_id, fact.conversation_id or "", fact.text),
            )
            connection.execute("INSERT OR REPLACE INTO facts_vectors(fact_id, vector) VALUES (?, ?)", (fact.id, vector.tobytes()))

    def search(self, *, tenant_id: str, user_id: str, account_id: str, conversation_id: str | None, query: str, limit: int = 8, user_ids: list[str] | None = None) -> list[tuple[str, float]]:
        words = _terms(query)
        if not words:
            return []
        authorized_users = tuple(dict.fromkeys(user_ids or [user_id]))
        slots = ",".join("?" for _ in authorized_users)
        expression = " OR ".join('"' + word.replace('"', '""') + '"' for word in words[:16])
        # Account memory is cross-session. Tenant, account, and approved user scope remain pre-filters.
        with sqlite3.connect(self.path) as connection:
            try:
                rows = connection.execute(
                    "SELECT fact_id, body, bm25(facts_fts) FROM facts_fts "
                    "WHERE facts_fts MATCH ? AND tenant_id = ? AND user_id IN (" + slots + ") AND account_id = ? LIMIT ?",
                    (expression, tenant_id, *authorized_users, account_id, limit * 4),
                ).fetchall()
            except sqlite3.OperationalError:
                return []
            query_vector = vectorize(query)
            ranked = []
            for fact_id, _body, bm25_score in rows:
                stored = connection.execute("SELECT vector FROM facts_vectors WHERE fact_id = ?", (fact_id,)).fetchone()
                cosine = float(np.dot(query_vector, np.frombuffer(stored[0], dtype=np.float32))) if stored else 0.0
                lexical = 1.0 / (1.0 + max(0.0, float(bm25_score)))
                ranked.append((fact_id, 0.65 * lexical + 0.35 * max(0.0, cosine)))
        return sorted(ranked, key=lambda item: item[1], reverse=True)[:limit]


class AzureHybridSearch:
    """Azure AI Search hybrid text/vector adapter with mandatory OData pre-filters."""

    def __init__(self):
        self._client = None

    async def _get_client(self):
        if self._client is None:
            from azure.core.credentials import AzureKeyCredential
            from azure.identity.aio import DefaultAzureCredential
            from azure.search.documents.aio import SearchClient
            credential = AzureKeyCredential(settings.azure_search_api_key) if settings.azure_search_api_key else DefaultAzureCredential()
            self._client = SearchClient(settings.azure_search_endpoint, settings.azure_search_index, credential)
        return self._client

    async def index_fact(self, fact: Any) -> None:
        if not settings.azure_search_endpoint or not settings.azure_search_index:
            return
        try:
            client = await self._get_client()
            document = {
                "id": fact.id, "fact_id": fact.id, "tenant_id": fact.tenant_id,
                "user_id": fact.user_id, "account_id": fact.account_id,
                "conversation_id": fact.conversation_id or "", "body": fact.text,
                settings.azure_search_vector_field: vectorize(fact.text, settings.azure_search_dimensions).tolist(),
            }
            await client.upload_documents(documents=[document])
        except Exception:
            return

    async def search(self, *, tenant_id: str, user_id: str, account_id: str, conversation_id: str | None, query: str, limit: int = 8, user_ids: list[str] | None = None):
        if not settings.azure_search_endpoint or not settings.azure_search_index:
            return []
        try:
            from azure.search.documents.models import VectorizedQuery
            client = await self._get_client()
            safe = lambda value: str(value).replace("'", "''")
            users = tuple(dict.fromkeys(user_ids or [user_id]))
            filters = [
                "tenant_id eq '" + safe(tenant_id) + "'",
                "(" + " or ".join("user_id eq '" + safe(item) + "'" for item in users) + ")",
                "account_id eq '" + safe(account_id) + "'",
            ]
            vector_query = VectorizedQuery(
                vector=vectorize(query, settings.azure_search_dimensions).tolist(),
                k_nearest_neighbors=limit,
                fields=settings.azure_search_vector_field,
            )
            # Azure applies the same tenant/account/authorized-user filter before lexical or vector scoring.
            results = await client.search(
                search_text=query, vector_queries=[vector_query],
                vector_filter_mode="preFilter", filter=" and ".join(filters), top=limit,
            )
            output = []
            async for item in results:
                output.append((str(item.get("fact_id") or item.get("id")), float(item.get("@search.score", 0.0)), str(item.get("body", ""))))
            return output
        except Exception:
            return []

    async def close(self):
        if self._client is not None:
            await self._client.close()
            self._client = None


local_search = LocalSearchStore()
azure_search = AzureHybridSearch()
