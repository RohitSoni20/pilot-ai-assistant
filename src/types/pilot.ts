export type Account = {
  id: string;
  name: string;
  industry: string;
  initials: string;
  color: string;
  renewal: string;
  health: string;
};

export type Contact = {
  id: string;
  name: string;
  role: string;
  preference: string;
  initials: string;
  color: string;
  email?: string | null;
  phone?: string | null;
};

export type MemoryFact = {
  id: string;
  account_id: string;
  text: string;
  category: string;
  source: string;
  updated_at: string;
  pinned: boolean;
};

export type SessionSummary = {
  id: string;
  account_id: string;
  title: string;
  updated_at: string;
  preview: string;
  kind: string;
  owner_user_id?: string;
};

export type ConversationMember = {
  id: string;
  name: string;
  role: "Owner" | "Admin" | "Account manager";
  permission: "owner" | "admin" | "continue" | "view";
  permission_id?: string;
  status?: "pending" | "approved" | "revoked";
};

export type CurrentUser = {
  user_id: string;
  tenant_id: string;
  role: "ADMIN" | "ACCOUNT_MANAGER" | "COLLABORATOR" | "VIEWER";
  email?: string | null;
};

export type ConversationRecord = {
  id: string;
  account_id: string;
  owner_user_id: string;
  title: string;
  created_ts: string;
  updated_ts: string;
};

export type SharePermission = {
  id: string;
  conversation_id: string;
  user_id: string;
  role: "viewer" | "editor";
  status: "pending" | "approved" | "revoked";
  granted_by: string;
};

export type ContactActionResult = {
  action_id: string;
  status: string;
  draft: string;
  contact_id: string;
  conversation_id: string | null;
};

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
  sources?: { label: string; fact_id?: string }[];
  abstained?: boolean;
};

export type ChatRequest = {
  user_id: string;
  session_id: string;
  account_id: string;
  message: string;
  ts: string;
};

export type StreamChunk = {
  token?: string;
  done?: boolean;
  input_tokens?: number;
  sources?: { label: string; fact_id?: string }[];
  abstained?: boolean;
  memory_updates?: MemoryFact[];
};

export type BootstrapData = {
  accounts: Account[];
  contacts: Record<string, Contact[]>;
  memories: Record<string, MemoryFact[]>;
  sessions: SessionSummary[];
  messages: Record<string, ChatMessage[]>;
  highlights: Record<string, string[]>;
};

export type ContactDraftRequest = {
  conversation_id?: string;
  topic: string;
  message?: string;
};

export type AccountDraft = {
  name: string;
  industry?: string;
  renewal_date?: string | null;
  health?: string;
};

export type ContactDraft = {
  name: string;
  role?: string;
  email?: string;
  phone?: string;
  preference?: string;
};

export type PilotAdapter = {
  getBootstrapData: () => Promise<BootstrapData>;
  streamMessage: (request: ChatRequest, signal?: AbortSignal) => AsyncGenerator<StreamChunk>;
};
