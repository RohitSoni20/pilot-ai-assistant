"use client";

import { useEffect, useState } from "react";
import ClientSwitcher from "@/components/ClientSwitcherLive";
import SessionHistoryList from "@/components/SessionHistoryList";
import ChatCanvas from "@/components/ChatCanvas";
import MemoryDrawer from "@/components/MemoryDrawer";
import EnvironmentBadge from "@/components/EnvironmentBadgeLive";
import ErrorBoundary from "@/components/ErrorBoundary";
import { config } from "@/lib/config";
import { makeMemory, mockClient, seedData } from "@/lib/api/mockClient";
import { pilotClient } from "@/lib/api/liveClient";
import type {
  Account, AccountDraft, BootstrapData, ChatMessage, Contact, ContactDraft,
  ConversationMember, CurrentUser, MemoryFact, SessionSummary
} from "@/types/pilot";

const mockMembers: ConversationMember[] = [
  { id: "owner", name: "Rohit Soni", role: "Owner", permission: "owner", status: "approved" },
  { id: "asha", name: "Asha Menon", role: "Account manager", permission: "continue", status: "approved" }
];

function displayName(userId: string) {
  return userId.replace(/[._-]+/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function accountColor(id: string) {
  return id === "acme" ? "clay" : id === "contoso" ? "sage" : "blue";
}

function accountInitials(name: string) {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((word) => word[0]).join("").toUpperCase();
}

export default function PilotWorkspace() {
  const [data, setData] = useState<BootstrapData>(seedData);
  const [accountId, setAccountId] = useState("acme");
  const [sessionId, setSessionId] = useState("s-acme-1");
  const [currentUser, setCurrentUser] = useState<CurrentUser>({ user_id: "demo-user", tenant_id: "pilot-local", role: "ACCOUNT_MANAGER" });
  const [memoryOpen, setMemoryOpen] = useState(true);
  const [navOpen, setNavOpen] = useState(false);
  const [focus, setFocus] = useState<string>();
  const [toast, setToast] = useState("");
  const [draft, setDraft] = useState("");
  const [accessBySession, setAccessBySession] = useState<Record<string, ConversationMember[]>>({});
  const [accountCreateOpen, setAccountCreateOpen] = useState(false);
  const [newAccountName, setNewAccountName] = useState("");
  const [newAccountIndustry, setNewAccountIndustry] = useState("");

  const client = config.apiMode === "mock" ? mockClient : pilotClient;
  const account: Account = data.accounts.find((item) => item.id === accountId) ?? data.accounts[0] ?? {
    id: "", name: "Your workspace", industry: "Add an account to begin", initials: "YW", color: "clay", renewal: "Renewal date not set", health: "On track"
  };
  const sessions = data.sessions.filter((item) => item.account_id === accountId);
  const session = sessionId ? data.sessions.find((item) => item.id === sessionId && item.account_id === accountId) ?? sessions[0] : undefined;
  const conversationKey = session?.id ?? "new-" + accountId;
  const messages = data.messages[conversationKey] ?? [];
  const ownerUserId = session?.owner_user_id ?? currentUser.user_id;
  const canManageAccess = config.apiMode === "mock" || currentUser.role === "ADMIN" || ownerUserId === currentUser.user_id;
  const accessMembers = config.apiMode === "mock"
    ? accessBySession[conversationKey] ?? mockMembers
    : accessBySession[conversationKey] ?? [];

  useEffect(() => {
    if (config.apiMode !== "live") return;
    let active = true;
    Promise.all([pilotClient.getBootstrapData(), pilotClient.getCurrentUser()])
      .then(([bootstrap, user]) => {
        if (!active) return;
        setData(bootstrap);
        setCurrentUser(user);
        const firstAccount = bootstrap.accounts[0];
        if (firstAccount) {
          setAccountId(firstAccount.id);
          setSessionId(bootstrap.sessions.find((item) => item.account_id === firstAccount.id)?.id ?? "");
        }
      })
      .catch((error: unknown) => {
        if (active) setToast(error instanceof Error ? error.message : "Could not load live account data.");
      });
    return () => { active = false; };
  }, []);

  function notify(message: string) {
    setToast(message);
    window.setTimeout(() => setToast(""), 3000);
  }

  function updateMessages(update: ChatMessage[] | ((old: ChatMessage[]) => ChatMessage[])) {
    setData((current) => {
      const old = current.messages[conversationKey] ?? [];
      const next = typeof update === "function" ? update(old) : update;
      return { ...current, messages: { ...current.messages, [conversationKey]: next } };
    });
  }

  function addStreamedMemories(facts: MemoryFact[]) {
    setData((current) => {
      const memories = { ...current.memories };
      for (const fact of facts) memories[fact.account_id] = [fact, ...(memories[fact.account_id] ?? []).filter((item) => item.id !== fact.id)];
      return { ...current, memories };
    });
  }

  function switchAccount(id: string) {
    setAccountId(id);
    setSessionId(data.sessions.find((item) => item.account_id === id)?.id ?? "");
    setDraft("");
    setNavOpen(false);
    setFocus(undefined);
    setMemoryOpen(true);
  }

  async function createConversation(id: string, title = "New conversation"): Promise<SessionSummary> {
    const conversation = await pilotClient.createConversation(id, title);
    const summary: SessionSummary = {
      id: conversation.id,
      account_id: conversation.account_id,
      title: conversation.title,
      updated_at: "Just now",
      preview: "Continue this conversation",
      kind: "Conversation",
      owner_user_id: conversation.owner_user_id
    };
    setData((current) => ({ ...current, sessions: [summary, ...current.sessions], messages: { ...current.messages, [summary.id]: [] } }));
    setAccountId(id);
    setSessionId(summary.id);
    return summary;
  }

  async function selectSession(id: string) {
    if (id === "new") {
      setDraft("");
      setNavOpen(false);
      if (config.apiMode === "live") {
        try { await createConversation(accountId); }
        catch (error) { notify(error instanceof Error ? error.message : "Could not start a conversation."); }
      } else {
        setSessionId("");
      }
      return;
    }
    const selected = data.sessions.find((item) => item.id === id);
    if (selected) {
      setAccountId(selected.account_id);
      setSessionId(id);
      setDraft("");
      setNavOpen(false);
    }
  }

  async function addMemory(text: string) {
    try {
      if (config.apiMode === "live") {
        const fact = await pilotClient.createMemory(accountId, text);
        setData((current) => ({ ...current, memories: { ...current.memories, [accountId]: [fact, ...(current.memories[accountId] ?? []).filter((item) => item.id !== fact.id)] } }));
      } else {
        const fact = makeMemory(accountId, text);
        setData((current) => ({ ...current, memories: { ...current.memories, [accountId]: [fact, ...(current.memories[accountId] ?? [])] } }));
      }
      notify("Saved to " + account.name + " memory");
    } catch (error) { notify(error instanceof Error ? error.message : "Could not save memory."); }
  }

  async function archiveMemory(id: string) {
    try {
      if (config.apiMode === "live") await pilotClient.archiveMemory(accountId, id);
      setData((current) => ({ ...current, memories: { ...current.memories, [accountId]: (current.memories[accountId] ?? []).filter((fact) => fact.id !== id) } }));
    } catch (error) { notify(error instanceof Error ? error.message : "Could not archive memory."); }
  }

  async function createContact(input: ContactDraft) {
    try {
      if (config.apiMode === "live") {
        const contact = await pilotClient.createContact(accountId, input);
        setData((current) => ({ ...current, contacts: { ...current.contacts, [accountId]: [...(current.contacts[accountId] ?? []), contact] } }));
      } else {
        const contact: Contact = { id: crypto.randomUUID(), ...input, role: input.role ?? "", preference: input.preference ?? "", initials: accountInitials(input.name), color: "peach" };
        setData((current) => ({ ...current, contacts: { ...current.contacts, [accountId]: [...(current.contacts[accountId] ?? []), contact] } }));
      }
      notify("Contact added to " + account.name);
    } catch (error) { notify(error instanceof Error ? error.message : "Could not add contact."); }
  }

  async function handleContactAction(contact: Contact, action: "add" | "call" | "message") {
    try {
      if (config.apiMode === "live") {
        let activeSession = session;
        if (!activeSession && action === "add") activeSession = await createConversation(accountId);
        if (action === "add") {
          if (!activeSession) throw new Error("Start a conversation first.");
          await pilotClient.addContactToConversation(activeSession.id, contact.id);
          notify(contact.name + " was added to this conversation");
        } else {
          const result = await pilotClient.requestContactAction(contact.id, action, {
            conversation_id: activeSession?.id,
            topic: "next steps for " + account.name,
            message: "Could we find a time to connect about " + account.name + "’s next steps?"
          });
          setDraft(result.draft);
          notify(action === "call" ? "Call request drafted for " + contact.name : "Message drafted for " + contact.name);
        }
      } else if (action === "add") {
        setDraft((current) => (current.trim() ? current + "\n" : "") + "@" + contact.name + " ");
      } else if (action === "call") {
        setDraft("Draft a concise request to " + contact.name + " for a 20-minute call about " + account.name + "’s next steps.");
      } else {
        setDraft("Draft a concise message to " + contact.name + " about " + account.name + "’s next steps.");
      }
      if (action !== "add" || config.apiMode === "mock") {
        setMemoryOpen(false);
        window.setTimeout(() => document.querySelector<HTMLTextAreaElement>('[aria-label="Message Pilot"]')?.focus(), 80);
      }
    } catch (error) { notify(error instanceof Error ? error.message : "Could not complete contact action."); }
  }

  async function openAccess() {
    if (!session) return;
    if (config.apiMode === "mock") return;
    try {
      const sharing = await pilotClient.listSharing(session.id);
      setAccessBySession((current) => ({
        ...current,
        [session.id]: sharing.filter((item) => item.status !== "revoked").map((item) => ({
          id: item.user_id,
          name: displayName(item.user_id),
          role: "Account manager",
          permission: item.role === "editor" ? "continue" : "view",
          permission_id: item.id,
          status: item.status
        }))
      }));
    } catch (error) { notify(error instanceof Error ? error.message : "Could not load conversation access."); }
  }

  async function grantAccess(userId: string, permission: "continue" | "view") {
    if (config.apiMode === "mock") {
      setAccessBySession((current) => ({ ...current, [conversationKey]: [...(current[conversationKey] ?? mockMembers).filter((member) => member.id !== userId), { id: userId, name: displayName(userId), role: "Account manager", permission, status: "approved" }] }));
      return;
    }
    if (!session) return;
    try {
      const request = await pilotClient.requestShare(session.id, userId, permission);
      if (canManageAccess) await pilotClient.approveShare(session.id, request.id);
      await openAccess();
      notify(canManageAccess ? "Access granted to " + displayName(userId) : "Access request sent for approval");
    } catch (error) { notify(error instanceof Error ? error.message : "Could not update conversation access."); }
  }

  async function approveAccess(permissionId: string) {
    if (!session) return;
    try { await pilotClient.approveShare(session.id, permissionId); await openAccess(); notify("Conversation access approved"); }
    catch (error) { notify(error instanceof Error ? error.message : "Could not approve access."); }
  }

  async function revokeAccess(userId: string) {
    if (config.apiMode === "mock") {
      setAccessBySession((current) => ({ ...current, [conversationKey]: (current[conversationKey] ?? mockMembers).filter((member) => member.id !== userId) }));
      return;
    }
    if (!session) return;
    try { await pilotClient.revokeShare(session.id, userId); await openAccess(); notify("Conversation access removed"); }
    catch (error) { notify(error instanceof Error ? error.message : "Could not remove access."); }
  }

  async function createAccount(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input: AccountDraft = { name: newAccountName.trim(), industry: newAccountIndustry.trim() };
    if (!input.name) return;
    try {
      if (config.apiMode === "live") {
        const created = await pilotClient.createAccount(input);
        const next: Account = { id: created.id, name: created.name, industry: created.industry, initials: accountInitials(created.name), color: accountColor(created.id), renewal: created.renewal_date ? "Renewal " + new Date(created.renewal_date).toLocaleDateString() : "Renewal date not set", health: created.health };
        setData((current) => ({ ...current, accounts: [...current.accounts, next], contacts: { ...current.contacts, [next.id]: [] }, memories: { ...current.memories, [next.id]: [] }, highlights: { ...current.highlights, [next.id]: [] } }));
        setAccountId(next.id);
        setSessionId("");
      } else {
        notify("Switch to live mode to save a new account.");
        return;
      }
      setAccountCreateOpen(false);
      setNewAccountName("");
      setNewAccountIndustry("");
      notify("Account created");
    } catch (error) { notify(error instanceof Error ? error.message : "Could not create account."); }
  }

  return (
    <div className={"app-shell" + (memoryOpen ? "" : " memory-collapsed")}>
      <div className={"left-rail" + (navOpen ? " open" : "")}>
        <div className="brand-lockup"><span className="brand-mark">p</span><span className="brand-name">pilot</span><span className="brand-note">CLIENT WORKSPACE</span></div>
        <div className="rail-content">
          <div className="eyebrow">Your accounts</div>
          <ClientSwitcher accounts={data.accounts} activeId={accountId} onSelect={switchAccount} onCreate={() => setAccountCreateOpen(true)} />
          <div className="boundary"><i />Private context · {account.name}</div>
          <ErrorBoundary title="Session history"><SessionHistoryList sessions={data.sessions} accounts={data.accounts} activeSessionId={sessionId} onSelect={(id) => void selectSession(id)} /></ErrorBoundary>
        </div>
        <div className="rail-footer"><div className="user-chip"><span className="user-photo">{accountInitials(displayName(currentUser.user_id))}</span>{displayName(currentUser.user_id)}</div><EnvironmentBadge /></div>
      </div>

      <ErrorBoundary title="Chat canvas">
        <ChatCanvas
          key={accountId + "-" + (session?.id ?? "new")}
          account={account}
          session={session}
          messages={messages}
          tokenLimit={config.tokenBudgetLimit}
          memoryOpen={memoryOpen}
          draft={draft}
          accessMembers={accessMembers}
          currentUserId={currentUser.user_id}
          ownerUserId={ownerUserId}
          canManageAccess={canManageAccess}
          onAccessOpen={() => void openAccess()}
          onGrantAccess={(userId, permission) => void grantAccess(userId, permission)}
          onApproveAccess={(permissionId) => void approveAccess(permissionId)}
          onRevokeAccess={(userId) => void revokeAccess(userId)}
          onToggleMemory={() => setMemoryOpen((value) => !value)}
          onDraftChange={setDraft}
          onMessages={updateMessages}
          onAccessChange={(members) => setAccessBySession((current) => ({ ...current, [conversationKey]: members }))}
          onMemoryUpdates={addStreamedMemories}
          onPin={addMemory}
          onSource={(id) => { setFocus(id); setMemoryOpen(true); if (id) window.setTimeout(() => document.getElementById("memory-" + id)?.scrollIntoView({ behavior: "smooth", block: "center" }), 80); }}
          onMobileMenu={() => setNavOpen(true)}
          stream={(request, signal) => client.streamMessage(request, signal)}
        />
      </ErrorBoundary>

      <ErrorBoundary title="Client memory">
        <MemoryDrawer
          account={account}
          contacts={data.contacts[accountId] ?? []}
          memories={data.memories[accountId] ?? []}
          highlights={data.highlights[accountId] ?? []}
          open={memoryOpen}
          onClose={() => setMemoryOpen(false)}
          onAdd={(text) => void addMemory(text)}
          onArchive={(id) => void archiveMemory(id)}
          onContactAction={(contact, action) => void handleContactAction(contact, action)}
          onCreateContact={(contact) => void createContact(contact)}
          focusFactId={focus}
        />
      </ErrorBoundary>
      {navOpen && <div className="drawer-backdrop show" style={{ zIndex: 31 }} onClick={() => setNavOpen(false)} />}
      {accountCreateOpen && <div className="access-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setAccountCreateOpen(false); }}><form className="access-dialog account-create" onSubmit={(event) => void createAccount(event)}><div className="access-title-row"><div><span className="eyebrow">New client</span><h2>Add an account</h2></div><button type="button" className="icon-button" onClick={() => setAccountCreateOpen(false)} aria-label="Close account form">×</button></div><label>Account name<input required value={newAccountName} onChange={(event) => setNewAccountName(event.target.value)} /></label><label>Industry<input value={newAccountIndustry} onChange={(event) => setNewAccountIndustry(event.target.value)} /></label><button className="primary-small" type="submit">Create account</button></form></div>}
      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
