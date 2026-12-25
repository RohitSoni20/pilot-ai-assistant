"use client";

import { useEffect, useState } from "react";
import ClientSwitcher from "@/components/ClientSwitcher";
import SessionHistoryList from "@/components/SessionHistoryList";
import ChatCanvas from "@/components/ChatCanvas";
import MemoryDrawer from "@/components/MemoryDrawer";
import EnvironmentBadge from "@/components/EnvironmentBadge";
import ErrorBoundary from "@/components/ErrorBoundary";
import PilotWorkspace from "@/components/PilotWorkspace";
import { config } from "@/lib/config";
import { makeMemory, mockClient, seedData } from "@/lib/api/mockClient";
import { pilotClient } from "@/lib/api/pilotClient";
import type { BootstrapData, ChatMessage, Contact, ConversationMember } from "@/types/pilot";

const initialMembers: ConversationMember[] = [
  { id: "owner", name: "Rohit Soni", role: "Owner", permission: "owner" },
  { id: "asha", name: "Asha Menon", role: "Account manager", permission: "continue" }
];

function MockHome() {
  const [data, setData] = useState<BootstrapData>(seedData);
  const [accountId, setAccountId] = useState("acme");
  const [sessionId, setSessionId] = useState("s-acme-1");
  const [memoryOpen, setMemoryOpen] = useState(true);
  const [navOpen, setNavOpen] = useState(false);
  const [focus, setFocus] = useState<string>();
  const [toast, setToast] = useState("");
  const [draft, setDraft] = useState("");
  const [accessBySession, setAccessBySession] = useState<Record<string, ConversationMember[]>>({});

  const adapter = config.apiMode === "mock" ? mockClient : pilotClient;
  const account = data.accounts.find((item) => item.id === accountId) ?? data.accounts[0];
  const sessions = data.sessions.filter((item) => item.account_id === accountId);
  const session = sessionId ? data.sessions.find((item) => item.id === sessionId && item.account_id === accountId) ?? sessions[0] : undefined;
  const conversationKey = session?.id ?? "new-" + accountId;
  const messages = data.messages[conversationKey] ?? [];
  const accessMembers = accessBySession[conversationKey] ?? initialMembers;

  useEffect(() => {
    if (config.apiMode === "live") {
      adapter.getBootstrapData().then(setData).catch(() => setToast("Could not load live account data."));
    }
  }, [adapter]);

  function updateMessages(update: ChatMessage[] | ((old: ChatMessage[]) => ChatMessage[])) {
    setData((current) => {
      const old = current.messages[conversationKey] ?? [];
      const next = typeof update === "function" ? update(old) : update;
      return { ...current, messages: { ...current.messages, [conversationKey]: next } };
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

  function selectSession(id: string) {
    if (id === "new") {
      setSessionId("");
      setDraft("");
      setNavOpen(false);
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

  function addMemory(text: string) {
    const fact = makeMemory(accountId, text);
    setData((current) => ({
      ...current,
      memories: { ...current.memories, [accountId]: [fact, ...(current.memories[accountId] ?? [])] }
    }));
    setToast("Saved to " + account.name + " memory");
    window.setTimeout(() => setToast(""), 2200);
  }

  function archiveMemory(id: string) {
    setData((current) => ({
      ...current,
      memories: { ...current.memories, [accountId]: (current.memories[accountId] ?? []).filter((fact) => fact.id !== id) }
    }));
  }

  function handleContactAction(contact: Contact, action: "add" | "call" | "message") {
    if (action === "add") {
      setDraft((current) => (current.trim() ? current + "\n" : "") + "@" + contact.name + " ");
    } else if (action === "call") {
      setDraft("Draft a concise request to " + contact.name + " for a 20-minute call about " + account.name + "’s next steps.");
    } else {
      setDraft("Draft a concise message to " + contact.name + " about " + account.name + "’s next steps.");
    }
    setMemoryOpen(false);
    window.setTimeout(() => document.querySelector<HTMLTextAreaElement>('[aria-label="Message Pilot"]')?.focus(), 80);
  }

  function openSource(id?: string) {
    setFocus(id);
    setMemoryOpen(true);
    if (id) window.setTimeout(() => document.getElementById("memory-" + id)?.scrollIntoView({ behavior: "smooth", block: "center" }), 80);
  }

  return (
    <div className={"app-shell" + (memoryOpen ? "" : " memory-collapsed")}>
      <div className={"left-rail" + (navOpen ? " open" : "")}>
        <div className="brand-lockup"><span className="brand-mark">p</span><span className="brand-name">pilot</span><span className="brand-note">CLIENT WORKSPACE</span></div>
        <div className="rail-content">
          <div className="eyebrow">Your accounts</div>
          <ClientSwitcher accounts={data.accounts} activeId={accountId} onSelect={switchAccount} />
          <div className="boundary"><i />Private context · {account.name}</div>
          <ErrorBoundary title="Session history">
            <SessionHistoryList sessions={data.sessions} accounts={data.accounts} activeSessionId={sessionId} onSelect={selectSession} />
          </ErrorBoundary>
        </div>
        <div className="rail-footer"><div className="user-chip"><span className="user-photo">RS</span>Rohit Soni</div><EnvironmentBadge /></div>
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
          onToggleMemory={() => setMemoryOpen((value) => !value)}
          onDraftChange={setDraft}
          onMessages={updateMessages}
          onAccessChange={(members) => setAccessBySession((current) => ({ ...current, [conversationKey]: members }))}
          onPin={addMemory}
          onSource={openSource}
          onMobileMenu={() => setNavOpen(true)}
          stream={(request, signal) => adapter.streamMessage(request, signal)}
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
          onAdd={addMemory}
          onArchive={archiveMemory}
          onContactAction={handleContactAction}
          focusFactId={focus}
        />
      </ErrorBoundary>
      {navOpen && <div className="drawer-backdrop show" style={{ zIndex: 31 }} onClick={() => setNavOpen(false)} />}
      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}

export default function Home() {
  return config.apiMode === "mock" ? <MockHome /> : <PilotWorkspace />;
}
