"use client";

import { useMemo, useState } from "react";
import type { Account } from "@/types/pilot";

type Props = {
  accounts: Account[];
  activeId: string;
  onSelect: (id: string) => void;
  onCreate: () => void;
};

export default function ClientSwitcherLive({ accounts, activeId, onSelect, onCreate }: Props) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const active = accounts.find((account) => account.id === activeId) ?? accounts[0];
  const shown = useMemo(() => accounts.filter((account) => account.name.toLowerCase().includes(query.toLowerCase())), [accounts, query]);
  if (!active) return <button className="switcher-button" onClick={onCreate}>＋ Add an account</button>;

  return (
    <div className="client-switcher">
      <button className="switcher-button" onClick={() => setOpen((value) => !value)} aria-expanded={open}>
        <span className={"account-avatar " + active.color}>{active.initials}</span>
        <span className="switcher-copy"><strong>{active.name}</strong><span>{active.industry}</span></span>
        <span className="chevron">⌄</span>
      </button>
      {open && <div className="switch-menu">
        <input className="switch-search" autoFocus placeholder="Find a client…" value={query} onChange={(event) => setQuery(event.target.value)} />
        {shown.map((account) => <button key={account.id} className={"switch-option" + (account.id === activeId ? " active" : "")} onClick={() => { onSelect(account.id); setOpen(false); setQuery(""); }}>
          <span className={"account-avatar small " + account.color}>{account.initials}</span><span><strong>{account.name}</strong><small>{account.industry}</small></span>
        </button>)}
        {shown.length === 0 && <p className="memory-empty">No matching accounts.</p>}
        <button className="switch-create" onClick={() => { setOpen(false); onCreate(); }}>＋ Add account</button>
      </div>}
    </div>
  );
}
