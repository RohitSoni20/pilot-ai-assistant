"use client";

import { useEffect, useRef, useState } from "react";
import type { Account, ChatMessage, ChatRequest, ConversationMember, MemoryFact, SessionSummary, StreamChunk } from "@/types/pilot";
import MessageBubble from "@/components/MessageBubble";
import TokenBudgetMeter from "@/components/TokenBudgetMeter";
import ConversationAccessPanel from "@/components/ConversationAccessPanel";
import { createLocalId, monotonicNow, trackStream } from "@/lib/telemetry";

const quickActions = ["Log call notes", "Prep meeting", "Draft 1-page follow-up", "Check renewal status"];

type Props = {
  account: Account;
  session?: SessionSummary;
  messages: ChatMessage[];
  tokenLimit: number;
  memoryOpen: boolean;
  draft: string;
  accessMembers: ConversationMember[];
  onToggleMemory: () => void;
  onDraftChange: (value: string) => void;
  onMessages: (messages: ChatMessage[] | ((old: ChatMessage[]) => ChatMessage[])) => void;
  onAccessChange: (members: ConversationMember[]) => void;
  currentUserId?: string;
  ownerUserId?: string;
  canManageAccess?: boolean;
  onAccessOpen?: () => void;
  onGrantAccess?: (userId: string, permission: "continue" | "view") => void;
  onApproveAccess?: (permissionId: string) => void;
  onRevokeAccess?: (userId: string) => void;
  onMemoryUpdates?: (facts: MemoryFact[]) => void;
  onPin: (text: string) => void;
  onSource: (factId?: string) => void;
  onMobileMenu: () => void;
  stream: (request: ChatRequest, signal?: AbortSignal) => AsyncGenerator<StreamChunk>;
};

export default function ChatCanvas({
  account, session, messages, tokenLimit, memoryOpen, draft, accessMembers,
  onToggleMemory, onDraftChange, onMessages, onAccessChange, currentUserId, ownerUserId,
  canManageAccess, onAccessOpen, onGrantAccess, onApproveAccess, onRevokeAccess,
  onMemoryUpdates, onPin, onSource, onMobileMenu, stream
}: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [tokens, setTokens] = useState(2410);
  const [accessOpen, setAccessOpen] = useState(false);
  const area = useRef<HTMLTextAreaElement>(null);
  const scroll = useRef<HTMLDivElement>(null);
  const abort = useRef<AbortController | null>(null);

  useEffect(() => {
    const pane = scroll.current;
    if (pane && pane.scrollHeight - pane.scrollTop - pane.clientHeight < 140) pane.scrollTop = pane.scrollHeight;
  }, [messages, busy]);

  async function send(text = draft) {
    const content = text.trim();
    if (!content || busy) return;
    const controller = new AbortController();
    abort.current = controller;
    setBusy(true);
    setError("");
    const started = monotonicNow();
    let firstToken = started;
    let usedTokens = tokens;
    const sessionId = session?.id ?? "new-" + account.id;
    const assistantId = createLocalId("assistant");
    onMessages([
      ...messages,
      { id: createLocalId("user"), role: "user", content, created_at: "Just now" },
      { id: assistantId, role: "assistant", content: "", created_at: "Just now" }
    ]);
    onDraftChange("");
    if (area.current) area.current.style.height = "auto";

    try {
      const request: ChatRequest = {
        user_id: "demo-user",
        session_id: sessionId,
        account_id: account.id,
        message: content,
        ts: new Date().toISOString()
      };
      for await (const chunk of stream(request, controller.signal)) {
        if (chunk.token) {
          if (firstToken === started) firstToken = monotonicNow();
          onMessages((current) => current.map((message) =>
            message.id === assistantId ? { ...message, content: message.content + chunk.token } : message
          ));
        }
        if (chunk.done) {
          usedTokens = chunk.input_tokens ?? usedTokens;
          setTokens(usedTokens);
          if (chunk.memory_updates?.length) onMemoryUpdates?.(chunk.memory_updates);
          onMessages((current) => current.map((message) =>
            message.id === assistantId ? { ...message, sources: chunk.sources ?? [], abstained: chunk.abstained } : message
          ));
        }
      }
      trackStream({
        session_id: sessionId, account_id: account.id,
        ttft_ms: Math.round(firstToken - started),
        duration_ms: Math.round(monotonicNow() - started),
        input_tokens: usedTokens
      });
    } catch (cause) {
      if (!controller.signal.aborted) {
        setError("Your message couldn’t reach Pilot. Check the connection and retry.");
        onDraftChange(content);
        onMessages((current) => current.filter((message) => message.id !== assistantId));
        trackStream({
          session_id: sessionId, account_id: account.id, ttft_ms: 0,
          duration_ms: Math.round(monotonicNow() - started), input_tokens: usedTokens,
          error: cause instanceof Error ? cause.message : "unknown"
        });
      }
    } finally {
      setBusy(false);
      abort.current = null;
    }
  }

  function resizeDraft(value: string) {
    onDraftChange(value);
    if (area.current) {
      area.current.style.height = "auto";
      area.current.style.height = Math.min(area.current.scrollHeight, 120) + "px";
    }
  }

  function runQuickAction(action: string) {
    if (action === "Log call notes") {
      resizeDraft("Call notes: ");
      area.current?.focus();
      return;
    }
    const prompt = action === "Check renewal status"
      ? "What is the latest renewal status and next step?"
      : action === "Draft 1-page follow-up"
        ? "Draft a one-page follow-up for my next client conversation."
        : "Help me prepare for the next client meeting.";
    void send(prompt);
  }

  function exportThread() {
    const body = messages.map((message) => (message.role === "user" ? "You" : "Pilot") + ": " + message.content).join("\n\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([body], { type: "text/markdown" }));
    link.download = account.name.toLowerCase().replaceAll(" ", "-") + "-conversation.md";
    link.click();
    URL.revokeObjectURL(link.href);
  }

  return (
    <main className="center-pane">
      <header className="context-bar">
        <div className="context-left">
          <button className="mobile-menu" onClick={onMobileMenu} aria-label="Open client navigation">☰</button>
          <div className="context-client">
            <span className={"account-avatar " + account.color}>{account.initials}</span>
            <div><div className="context-label">Active client</div><strong>{account.name}</strong></div>
          </div>
        </div>
        <div className="context-right">
          <TokenBudgetMeter used={tokens} limit={tokenLimit} />
          <button className="memory-toggle" onClick={onToggleMemory} aria-expanded={memoryOpen}>
            <span className="icon">▤</span><span>Client memory</span>
          </button>
        </div>
      </header>

      <div className="chat-scroll" ref={scroll}>
        <div className="chat-column">
          <div className="session-intro">
            <div>
              <div className="session-kicker"><span className="kicker-dot" /> {session?.kind ?? "New session"} · {session?.updated_at ?? "Just now"}</div>
              <h1>{session?.title ?? "New conversation"}</h1>
              <p>Private workspace for {account.name}</p>
            </div>
            <div className="intro-actions">
              <button className="share-button" disabled={!session} title={!session ? "Send a message to start this conversation first" : "Manage conversation access"} onClick={() => { setAccessOpen(true); onAccessOpen?.(); }}><span aria-hidden="true">↗</span> Share</button>
              <button className="icon-button" title="Export conversation" aria-label="Export conversation" onClick={exportThread}>↓</button>
            </div>
          </div>
          <div className="date-divider">Today</div>
          {messages.map((message) => (
            <MessageBubble key={message.id} message={message} accountName={account.name} onPin={onPin} onSource={onSource} />
          ))}
          {busy && !messages[messages.length - 1]?.content && (
            <div className="message-row"><span className="message-avatar">p</span><div><div className="message-meta"><strong>Pilot</strong><span>Writing…</span></div><div className="typing-dots"><span /><span /><span /></div></div></div>
          )}
        </div>
      </div>

      <div className="composer-wrap">
        <div className="quick-actions">
          {quickActions.map((action) => <button key={action} className="quick-chip" onClick={() => runQuickAction(action)}>{action}</button>)}
        </div>
        {error && <div className="error-note">{error}<button onClick={() => void send()}>Retry</button></div>}
        <div className="composer">
          <textarea
            ref={area}
            rows={1}
            value={draft}
            aria-label="Message Pilot"
            placeholder={"Tell Pilot what to build, plan, or discuss for " + account.name + "…"}
            onChange={(event) => resizeDraft(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                void send();
              }
            }}
          />
          <button className="send-button" disabled={!busy && !draft.trim()} aria-label={busy ? "Stop response" : "Send message"} onClick={() => busy ? abort.current?.abort() : void send()}>
            {busy ? "■" : "↑"}
          </button>
        </div>
        <p className="composer-hint">Enter to send · Shift + Enter for a new line · Continue this thread with {account.name}</p>
      </div>
      <ConversationAccessPanel
        open={accessOpen}
        members={accessMembers}
        onClose={() => setAccessOpen(false)}
        onChange={onAccessChange}
        currentUserId={currentUserId}
        ownerUserId={ownerUserId}
        canManage={canManageAccess}
        onGrant={onGrantAccess}
        onApprove={onApproveAccess}
        onRevoke={onRevokeAccess}
      />
    </main>
  );
}
