"use client";

import { useState } from "react";
import type { ConversationMember } from "@/types/pilot";

type Props = {
  open: boolean;
  members: ConversationMember[];
  onClose: () => void;
  onChange: (members: ConversationMember[]) => void;
  currentUserId?: string;
  ownerUserId?: string;
  canManage?: boolean;
  onGrant?: (userId: string, permission: "continue" | "view") => void;
  onApprove?: (permissionId: string) => void;
  onRevoke?: (userId: string) => void;
};

export default function ConversationAccessPanel({
  open, members, onClose, onChange, currentUserId, ownerUserId, canManage,
  onGrant, onApprove, onRevoke
}: Props) {
  const [userId, setUserId] = useState("");
  const [permission, setPermission] = useState<"continue" | "view">("continue");
  const [busy, setBusy] = useState(false);
  if (!open) return null;

  const ownerCanManage = canManage ?? true;
  async function grant() {
    const target = userId.trim();
    if (!target || busy) return;
    setBusy(true);
    try {
      if (onGrant) onGrant(target, permission);
      else onChange([...members.filter((member) => member.id !== target), {
        id: target, name: target, role: "Account manager", permission
      }]);
      setUserId("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="access-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="access-dialog" role="dialog" aria-modal="true" aria-labelledby="access-title">
        <div className="access-title-row">
          <div><span className="eyebrow">Conversation sharing</span><h2 id="access-title">Manage access</h2></div>
          <button className="icon-button" onClick={onClose} aria-label="Close access panel">×</button>
        </div>
        <p className="access-description">Add an account manager by their workspace user ID. They can return to this thread with its existing context.</p>
        <div className="owner-row">
          <span className="contact-avatar">{(ownerUserId ?? "owner").slice(0, 2).toUpperCase()}</span>
          <div><strong>{ownerUserId ?? "Conversation owner"}</strong><small>Owner · Full control</small></div>
          <span className="permission-chip">Owner</span>
        </div>

        {ownerCanManage ? <>
          <div className="access-label">Add a manager</div>
          <div className="access-add-row">
            <input value={userId} onChange={(event) => setUserId(event.target.value)} placeholder="Workspace user ID" aria-label="Workspace user ID" />
            <select value={permission} onChange={(event) => setPermission(event.target.value as "continue" | "view")} aria-label="Choose access permission">
              <option value="continue">Can continue</option><option value="view">View only</option>
            </select>
            <button className="primary-small" disabled={!userId.trim() || busy} onClick={() => void grant()}>{busy ? "Saving…" : "Grant access"}</button>
          </div>
        </> : <div className="admin-access"><span>✦</span><p>Only the conversation owner or a workspace admin can grant access.</p></div>}

        <div className="member-list">
          {members.map((member) => (
            <div className="member-row" key={member.id}>
              <span className="contact-avatar olive">{member.name.split(" ").map((part) => part[0]).slice(0, 2).join("").toUpperCase()}</span>
              <div className="member-copy"><strong>{member.name}</strong><small>{member.status === "pending" ? "Waiting for approval" : member.role}</small></div>
              <span className="permission-chip">{member.permission === "continue" ? "Can continue" : "View only"}</span>
              {member.status === "pending" && ownerCanManage && member.permission_id && <button className="primary-small" onClick={() => onApprove?.(member.permission_id!)}>Approve</button>}
              {member.status !== "pending" && ownerCanManage && <select value={member.permission === "continue" ? "continue" : "view"} onChange={(event) => onGrant?.(member.id, event.target.value as "continue" | "view")} aria-label={`Permission for ${member.name}`}><option value="continue">Can continue</option><option value="view">View only</option></select>}
              {ownerCanManage && <button className="remove-access" onClick={() => onRevoke ? onRevoke(member.id) : onChange(members.filter((item) => item.id !== member.id))} aria-label={`Remove ${member.name}`}>×</button>}
            </div>
          ))}
          {members.length === 0 && <p className="memory-empty">No account managers have access yet.</p>}
        </div>
        <div className="admin-access"><span>✦</span><p><strong>Workspace admins</strong> can restore access and manage ownership if needed.</p></div>
        <p className="access-demo-note">Access is saved in the backend. Pending requests become active only after owner or admin approval.</p>
      </section>
    </div>
  );
}
