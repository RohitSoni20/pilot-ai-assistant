"use client";

import { useMemo, useState } from "react";
import type { Account, SessionSummary } from "@/types/pilot";

type Props = {
  sessions: SessionSummary[];
  accounts: Account[];
  activeSessionId: string;
  onSelect: (id: string) => void;
};

export default function SessionHistoryList({ sessions, accounts, activeSessionId, onSelect }: Props) {
  const [query, setQuery] = useState("");
  const rows = useMemo(() => sessions.filter((session) => {
    const account = accounts.find((item) => item.id === session.account_id);
    const searchable = [session.title, session.preview, session.updated_at, account?.name ?? ""].join(" ").toLowerCase();
    return searchable.includes(query.toLowerCase());
  }), [sessions, accounts, query]);

  return (
    <section className="rail-section">
      <div className="section-heading"><span className="eyebrow">Recent work</span><button title="New conversation" onClick={() => onSelect("new")}>＋</button></div>
      <input className="switch-search history-search" placeholder="Search sessions or clients…" value={query} onChange={(event) => setQuery(event.target.value)} />
      <div className="history-scroll" aria-label="Recent conversations">
        {accounts.map((account) => {
          const group = rows.filter((session) => session.account_id === account.id);
          if (!group.length) return null;
          return (
            <div className="history-group" key={account.id}>
              <div className="history-account">{account.name}</div>
              <div className="history-list">{group.map((session) => (
                <button key={session.id} className={"history-row" + (session.id === activeSessionId ? " active" : "")} onClick={() => onSelect(session.id)}>
                  <span className="history-icon">{session.kind === "Meeting prep" ? "✳" : session.kind === "Follow-up" ? "↗" : "◷"}</span>
                  <span className="history-copy"><strong>{session.title}</strong><span>{session.preview}</span></span>
                  <span className="history-date">{session.updated_at}</span>
                </button>
              ))}</div>
            </div>
          );
        })}
        {rows.length === 0 && <p className="memory-empty">No sessions match that search.</p>}
      </div>
    </section>
  );
}
