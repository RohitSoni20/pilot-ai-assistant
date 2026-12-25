"use client";

import { useState } from "react";
import type { Account, Contact, ContactDraft, MemoryFact } from "@/types/pilot";

type Props = {
  account: Account;
  contacts: Contact[];
  memories: MemoryFact[];
  highlights: string[];
  open: boolean;
  onClose: () => void;
  onAdd: (text: string) => void;
  onArchive: (id: string) => void;
  onContactAction: (contact: Contact, action: "add" | "call" | "message") => void;
  onCreateContact?: (contact: ContactDraft) => void;
  focusFactId?: string;
};

export default function MemoryDrawer({ account, contacts, memories, highlights, open, onClose, onAdd, onArchive, onContactAction, onCreateContact, focusFactId }: Props) {
  const [draft, setDraft] = useState("");
  const [contactOpen, setContactOpen] = useState(false);
  const [contactName, setContactName] = useState("");
  const [contactRole, setContactRole] = useState("");
  const [contactPreference, setContactPreference] = useState("");
  function add() {
    if (!draft.trim()) return;
    onAdd(draft.trim());
    setDraft("");
  }

  return (
    <>
      <div className={"drawer-backdrop" + (open ? " show" : "")} onClick={onClose} />
      <aside className={"memory-pane" + (open ? " open" : "")} aria-label="Client memory">
        <div className="memory-header">
          <div className="memory-heading-row"><h2>Client memory</h2><button className="icon-button" onClick={onClose} aria-label="Close client memory">×</button></div>
          <p>Only details recorded for this account.</p>
          <div className="memory-client"><span className={"account-avatar small " + account.color}>{account.initials}</span><div><strong>{account.name}</strong><span>{account.renewal} · {account.health}</span></div></div>
        </div>
        <div className="memory-scroll">
          <section className="memory-section">
            <div className="memory-section-head"><h3>Key contacts</h3>{onCreateContact && <button onClick={() => setContactOpen((value) => !value)}>＋ Add</button>}</div>
            {contactOpen && onCreateContact && <form className="contact-create" onSubmit={(event) => { event.preventDefault(); if (!contactName.trim()) return; onCreateContact({ name: contactName.trim(), role: contactRole.trim(), preference: contactPreference.trim() }); setContactName(""); setContactRole(""); setContactPreference(""); setContactOpen(false); }}>
              <input required aria-label="Contact name" placeholder="Name" value={contactName} onChange={(event) => setContactName(event.target.value)} />
              <input aria-label="Contact role" placeholder="Role" value={contactRole} onChange={(event) => setContactRole(event.target.value)} />
              <input aria-label="Contact preference" placeholder="Communication preference" value={contactPreference} onChange={(event) => setContactPreference(event.target.value)} />
              <button className="primary-small" type="submit">Save contact</button>
            </form>}
            {contacts.map((contact) => (
              <div className="contact-card" key={contact.id}>
                <span className={"contact-avatar " + contact.color}>{contact.initials}</span>
                <div className="contact-copy"><strong>{contact.name}</strong><span>{contact.role}</span><em className="contact-pref">{contact.preference}</em></div>
                <div className="contact-actions">
                  <button title={"Add " + contact.name + " to the conversation"} onClick={() => onContactAction(contact, "add")}>＋ Chat</button>
                  <button title={"Draft a call request for " + contact.name} onClick={() => onContactAction(contact, "call")}>Call</button>
                  <button title={"Draft a message to " + contact.name} onClick={() => onContactAction(contact, "message")}>Message</button>
                </div>
              </div>
            ))}
          </section>
          <section className="memory-section">
            <div className="memory-section-head"><h3>Pinned preferences & rules</h3><span className="memory-category">{memories.length} saved</span></div>
            {memories.map((fact) => (
              <article key={fact.id} id={"memory-" + fact.id} className="memory-card" style={focusFactId === fact.id ? { outline: "2px solid #AD8B73" } : undefined}>
                <div className="memory-topline"><span className="memory-category">{fact.category}</span><span className="memory-state">{fact.pinned ? "Pinned" : "Saved"}</span></div>
                <p>{fact.text}</p><small>{fact.source} · {fact.updated_at}</small>
                <div className="memory-controls"><button onClick={() => onArchive(fact.id)}>Archive</button><button onClick={() => onAdd(fact.text)}>＋ Add note</button></div>
              </article>
            ))}
            {memories.length === 0 && <p className="memory-empty">No saved memory for {account.name} yet.</p>}
            <div className="quick-add"><input aria-label="Add client memory" placeholder="Remember something…" value={draft} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") add(); }} /><button onClick={add} aria-label="Save memory">＋</button></div>
          </section>
          <section className="memory-section">
            <div className="memory-section-head"><h3>Recent call highlights</h3><span className="memory-state">Latest first</span></div>
            <ul className="highlights-list">{highlights.map((item, index) => <li key={index}>{item}</li>)}</ul>
          </section>
          <p className="memory-empty">Memory is isolated to this account. Switch clients to see a different record.</p>
        </div>
      </aside>
    </>
  );
}
