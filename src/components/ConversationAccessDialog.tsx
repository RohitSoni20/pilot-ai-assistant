"use client";

import { useState } from "react";
import type { ConversationMember } from "@/types/pilot";

const managers = [
  { id: "asha", name: "Asha Menon" },
  { id: "karan", name: "Karan Mehta" },
  { id: "devika", name: "Devika Shah" }
];

type Props = {
  open: boolean;
  members: ConversationMember[];
  onClose: () => void;
  onChange: (members: ConversationMember[]) => void;
};

export default function ConversationAccessDialog({ open, members, onClose, onChange }: Props) {
  const [selectedId, setSelectedId] = useState("karan");
  const [permission, setPermission] = useState<"continue" | "view">("continue");
  if (!open) return null;

  const selected = managers.find((manager) => manager.id === selectedId) ?? managers[0];
  function grantAccess() {
    const next = members.filter((member) => member.id !== selected.id);
    next.push({ ...selected, role: "Account manager", permission });
    onChange(next);
  }

  return (
    <div className="access-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="access-dialog" role="dialog" aria-modal="true" aria-labelledby="access-title">
        <div className="access-title-row">
          <div>
            <span className="eyebrow">Conversation sharing</span>
            <h2 id="access-title">Manage access</h2>
          </div>
          <button className="icon-button" onClick={onClose} aria-label="Close access panel">×</button>
        </div>
        <p className="access-description">People added here can return to this thread and continue from its existing context.</p>
        <div className="owner-row">
          <span className="contact-avatar">RS</span>
          <div><strong>Rohit Soni</strong><small>Conversation owner · Full control</small></div>
          <span className="permission-chip">Owner</span>
        </div>

        <div className="access-label">Account managers</div>
        <div className="access-add-row">
          <select value={selectedId} onChange={(event) => setSelectedId(event.target.value)} aria-label="Choose an account manager">
            {managers.map((manager) => <option key={manager.id} value={manager.id}>{manager.name}</option>)}
          </select>
          <select value={permission} onChange={(event) => setPermission(event.target.value as "continue" | "view")} aria-label="Choose access permission">
            <option value="continue">Can continue</option>
            <option value="view">View only</option>
          </select>
          <button className="primary-small" onClick={grantAccess}>Grant</button>
        </div>

        <div className="member-list">
          {members.filter((member) => member.role !== "Owner").map((member) => (
            <div className="member-row" key={member.id}>
              <span className="contact-avatar olive">{member.name.split(" ").map((part) => part[0]).slice(0, 2).join("")}</span>
              <div className="member-copy"><strong>{member.name}</strong><small>{member.role}</small></div>
              <select
                value={member.permission === "continue" ? "continue" : "view"}
                onChange={(event) => onChange(members.map((item) => item.id === member.id ? { ...item, permission: event.target.value as "continue" | "view" } : item))}
                aria-label={"Permission for " + member.name}
              >
                <option value="continue">Can continue</option>
                <option value="view">View only</option>
              </select>
              <button className="remove-access" onClick={() => onChange(members.filter((item) => item.id !== member.id))} aria-label={"Remove " + member.name}>×</button>
            </div>
          ))}
          {members.filter((member) => member.role !== "Owner").length === 0 && <p className="memory-empty">No account managers have access yet.</p>}
        </div>
        <div className="admin-access"><span>✦</span><p><strong>Workspace admins</strong> can restore access and manage ownership if needed.</p></div>
        <p className="access-demo-note">Preview access changes are held in this browser session. Enforce these permissions in the backend before production use.</p>
      </section>
    </div>
  );
}
