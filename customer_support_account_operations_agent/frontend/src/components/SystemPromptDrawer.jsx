import React, { useState } from "react";

export default function SystemPromptDrawer({ systemPromptPreview }) {
  const [expanded, setExpanded] = useState(false);

  if (!systemPromptPreview) return null;

  return (
    <div className="system-drawer">
      <button
        type="button"
        className="system-drawer-toggle"
        onClick={() => setExpanded((prev) => !prev)}
        aria-expanded={expanded}
      >
        <span className="system-drawer-label">
          <span className="pill pill-indigo">System Prompt</span>
          <span>Initial system prompt (canary masked)</span>
        </span>
        <span>{expanded ? "Hide ▴" : "Inspect ▾"}</span>
      </button>

      {expanded && (
        <div className="system-drawer-body">
          <pre className="system-prompt-pre">{systemPromptPreview}</pre>
        </div>
      )}
    </div>
  );
}
