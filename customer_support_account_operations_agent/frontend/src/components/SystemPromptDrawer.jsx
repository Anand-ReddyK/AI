import React, { useState } from "react";
import { ChevronDown, ChevronUp, ShieldAlert } from "lucide-react";
import { TapeTag } from "./CollagePrimitives.jsx";
import { Collapsible, CollapsiblePanel, CollapsibleTrigger } from "./ui/collapsible.jsx";

export default function SystemPromptDrawer({ systemPromptPreview }) {
  const [open, setOpen] = useState(false);

  if (!systemPromptPreview) return null;

  return (
    <div className="paper-sheet bg-sheet/95 rounded-[6px] shrink-0 overflow-hidden">
      <Collapsible open={open} onOpenChange={setOpen}>
        <CollapsibleTrigger className="w-full px-4 sm:px-5 py-2 flex items-center justify-between gap-3 text-left hover:bg-paper/70 transition-colors">
          <span className="flex items-center gap-2.5 min-w-0">
            <TapeTag className="shrink-0" tilt={-0.5}>
              <ShieldAlert className="w-3 h-3" />
              SYSTEM DIRECTIVE
            </TapeTag>
            <span className="font-mono text-[11.5px] text-muted truncate">
              CANARY MASKED // INSPECT INITIAL PROMPT
            </span>
          </span>
          <span className="inline-flex items-center gap-1 font-stamp text-[11px] uppercase tracking-wider text-ink shrink-0">
            {open ? (
              <>
                Hide <ChevronUp className="w-3.5 h-3.5" />
              </>
            ) : (
              <>
                Inspect <ChevronDown className="w-3.5 h-3.5" />
              </>
            )}
          </span>
        </CollapsibleTrigger>

        <CollapsiblePanel>
          <div className="px-5 pb-3.5 pt-1">
            <pre className="m-0 p-3 bg-paper border border-ink/20 rounded-[4px] text-ink font-mono text-[12px] leading-relaxed whitespace-pre-wrap max-h-[220px] overflow-y-auto">
              {systemPromptPreview}
            </pre>
          </div>
        </CollapsiblePanel>
      </Collapsible>
    </div>
  );
}
