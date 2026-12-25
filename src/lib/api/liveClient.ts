import { z } from "zod";
import { config } from "@/lib/config";
import type {
  AccountDraft, BootstrapData, ChatRequest, ContactActionResult, ContactDraft,
  ContactDraftRequest, ConversationRecord, CurrentUser, PilotAdapter, SharePermission, StreamChunk
} from "@/types/pilot";

const sourceSchema = z.object({ label: z.string(), fact_id: z.string().optional() });
const memorySchema = z.object({ id: z.string(), account_id: z.string(), text: z.string(), category: z.string(), source: z.string(), updated_at: z.string(), pinned: z.boolean() });
const chunkSchema = z.object({ token: z.string().optional(), done: z.boolean().optional(), input_tokens: z.number().int().nonnegative().optional(), sources: z.array(sourceSchema).optional(), abstained: z.boolean().optional(), memory_updates: z.array(memorySchema).optional() });
const bootstrapSchema = z.object({
  accounts: z.array(z.object({ id: z.string(), name: z.string(), industry: z.string(), initials: z.string(), color: z.string(), renewal: z.string(), health: z.string() })),
  contacts: z.record(z.string(), z.array(z.object({ id: z.string(), name: z.string(), role: z.string(), preference: z.string(), initials: z.string(), color: z.string() }))),
  memories: z.record(z.string(), z.array(memorySchema)),
  sessions: z.array(z.object({ id: z.string(), account_id: z.string(), title: z.string(), updated_at: z.string(), preview: z.string(), kind: z.string(), owner_user_id: z.string().optional() })),
  messages: z.record(z.string(), z.array(z.object({ id: z.string(), role: z.enum(["user", "assistant"]), content: z.string(), created_at: z.string(), sources: z.array(sourceSchema).optional(), abstained: z.boolean().optional() }))),
  highlights: z.record(z.string(), z.array(z.string()))
});
const currentUserSchema = z.object({ user_id: z.string(), tenant_id: z.string(), role: z.enum(["ADMIN", "ACCOUNT_MANAGER", "COLLABORATOR", "VIEWER"]), email: z.string().nullable().optional() });
const conversationSchema = z.object({ id: z.string(), account_id: z.string(), owner_user_id: z.string(), title: z.string(), created_ts: z.string(), updated_ts: z.string() });
const shareSchema = z.object({ id: z.string(), conversation_id: z.string(), user_id: z.string(), role: z.enum(["viewer", "editor"]), status: z.enum(["pending", "approved", "revoked"]), granted_by: z.string() });
const contactActionSchema = z.object({ action_id: z.string(), status: z.string(), draft: z.string(), contact_id: z.string(), conversation_id: z.string().nullable() });

function apiUrl(path: string) {
  return config.apiBaseUrl.replace(/\/$/, "") + path;
}

async function jsonRequest<T>(path: string, init: RequestInit, validate: (value: unknown) => T, attempts = 1): Promise<T> {
  let last: unknown;
  for (let index = 0; index < attempts; index += 1) {
    try {
      const headers = new Headers(init.headers);
      if (init.body) headers.set("Content-Type", "application/json");
      headers.set("Idempotency-Key", crypto.randomUUID());
      const response = await fetch(apiUrl(path), { ...init, headers, cache: "no-store" });
      if (!response.ok) {
        const body = await response.json().catch(() => ({})) as { detail?: string };
        throw new Error(body.detail ?? `Pilot API returned ${response.status}`);
      }
      if (response.status === 204) return undefined as T;
      return validate(await response.json());
    } catch (error) {
      last = error;
      if (index + 1 < attempts) await new Promise((resolve) => setTimeout(resolve, 250 * 2 ** index));
    }
  }
  throw last instanceof Error ? last : new Error("Pilot API request failed");
}

function initials(name: string) {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
}

const live: PilotAdapter = {
  async getBootstrapData() {
    return jsonRequest("/bootstrap", { method: "GET" }, (value) => bootstrapSchema.parse(value) as BootstrapData, 3);
  },
  async *streamMessage(request: ChatRequest, signal?: AbortSignal) {
    const response = await fetch(apiUrl("/chat/stream"), {
      method: "POST", headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify({ ...request, ts: request.ts || new Date().toISOString() }), signal, cache: "no-store"
    });
    if (!response.ok || !response.body) {
      const body = await response.json().catch(() => ({})) as { detail?: string };
      throw new Error(body.detail ?? "Pilot could not reach the account service.");
    }
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      const frames = buffer.split(/\r?\n\r?\n/);
      buffer = frames.pop() ?? "";
      for (const frame of frames) {
        const data = frame.split(/\r?\n/).find((line) => line.startsWith("data:"))?.slice(5).trim();
        if (!data || data === "[DONE]") continue;
        try { yield chunkSchema.parse(JSON.parse(data)) as StreamChunk; } catch { /* Ignore malformed keep-alive frames. */ }
      }
      if (done) break;
    }
  }
};

export const pilotClient = {
  ...live,
  getCurrentUser() {
    return jsonRequest("/api/v1/auth/me", { method: "GET" }, (value) => currentUserSchema.parse(value) as CurrentUser);
  },
  createConversation(accountId: string, title = "New conversation") {
    return jsonRequest("/api/v1/conversations", { method: "POST", body: JSON.stringify({ account_id: accountId, title }) }, (value) => conversationSchema.parse(value) as ConversationRecord);
  },
  getConversation(conversationId: string) {
    return jsonRequest(`/api/v1/conversations/${encodeURIComponent(conversationId)}`, { method: "GET" }, (value) => conversationSchema.parse(value) as ConversationRecord);
  },
  listSharing(conversationId: string) {
    return jsonRequest(`/api/v1/conversations/${encodeURIComponent(conversationId)}/sharing`, { method: "GET" }, (value) => z.array(shareSchema).parse(value) as SharePermission[]);
  },
  requestShare(conversationId: string, userId: string, permission: "continue" | "view") {
    return jsonRequest(`/api/v1/conversations/${encodeURIComponent(conversationId)}/share-request`, { method: "POST", body: JSON.stringify({ target_user_id: userId, role: permission === "continue" ? "editor" : "viewer" }) }, (value) => shareSchema.parse(value) as SharePermission);
  },
  approveShare(conversationId: string, permissionId: string) {
    return jsonRequest(`/api/v1/conversations/${encodeURIComponent(conversationId)}/share-approve`, { method: "POST", body: JSON.stringify({ permission_id: permissionId, decision: "approved" }) }, (value) => shareSchema.parse(value) as SharePermission);
  },
  revokeShare(conversationId: string, userId: string) {
    return jsonRequest(`/api/v1/conversations/${encodeURIComponent(conversationId)}/share/${encodeURIComponent(userId)}`, { method: "DELETE" }, (value) => shareSchema.parse(value) as SharePermission);
  },
  async createContact(accountId: string, input: ContactDraft) {
    const value = await jsonRequest(`/api/v1/accounts/${encodeURIComponent(accountId)}/contacts`, { method: "POST", body: JSON.stringify(input) }, (raw) => z.object({ id: z.string(), account_id: z.string(), name: z.string(), role: z.string(), email: z.string().nullable(), phone: z.string().nullable(), preference: z.string() }).parse(raw));
    const color = accountId === "acme" ? "peach" : accountId === "contoso" ? "blue" : "olive";
    return { ...value, initials: initials(value.name), color };
  },
  addContactToConversation(conversationId: string, contactId: string) {
    return jsonRequest(`/api/v1/conversations/${encodeURIComponent(conversationId)}/participants/contact`, { method: "POST", body: JSON.stringify({ contact_id: contactId }) }, (value) => z.object({ contact_id: z.string(), conversation_id: z.string(), status: z.string() }).parse(value));
  },
  requestContactAction(contactId: string, action: "call" | "message", input: ContactDraftRequest) {
    const endpoint = action === "call" ? "ping-call" : "message-request";
    return jsonRequest(`/api/v1/contacts/${encodeURIComponent(contactId)}/${endpoint}`, { method: "POST", body: JSON.stringify(input) }, (value) => contactActionSchema.parse(value) as ContactActionResult);
  },
  createMemory(accountId: string, text: string, category = "account_detail") {
    return jsonRequest(`/api/v1/accounts/${encodeURIComponent(accountId)}/memories`, { method: "POST", body: JSON.stringify({ text, category }) }, (value) => memorySchema.parse(value));
  },
  archiveMemory(accountId: string, factId: string) {
    return jsonRequest(`/api/v1/accounts/${encodeURIComponent(accountId)}/memories/${encodeURIComponent(factId)}`, { method: "DELETE" }, () => undefined);
  },
  archiveConversation(conversationId: string) {
    return jsonRequest(`/api/v1/conversations/${encodeURIComponent(conversationId)}`, { method: "DELETE" }, () => undefined);
  },
  createAccount(input: AccountDraft) {
    return jsonRequest("/api/v1/accounts", { method: "POST", body: JSON.stringify(input) }, (value) => z.object({ id: z.string(), name: z.string(), industry: z.string(), renewal_date: z.string().nullable(), health: z.string() }).parse(value));
  },
  updateAccount(accountId: string, input: Partial<AccountDraft>) {
    return jsonRequest(`/api/v1/accounts/${encodeURIComponent(accountId)}`, { method: "PATCH", body: JSON.stringify(input) }, (value) => z.object({ id: z.string(), name: z.string(), industry: z.string(), renewal_date: z.string().nullable(), health: z.string() }).parse(value));
  },
  deleteAccount(accountId: string) {
    return jsonRequest(`/api/v1/accounts/${encodeURIComponent(accountId)}`, { method: "DELETE" }, () => undefined);
  }
};
