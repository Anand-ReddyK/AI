import React, { useState } from "react";
import { ChevronDown, ChevronUp, ShieldAlert } from "lucide-react";
import { TapeTag } from "./CollagePrimitives.jsx";
import { Collapsible, CollapsiblePanel, CollapsibleTrigger } from "./ui/collapsible.jsx";

export default function SystemPromptDrawer({ systemPromptPreview }) {
  const [open, setOpen] = useState(false);

  if (!systemPromptPreview) return null;

  return (
    <div className="sketch-box-dashed bg-paper/90 shrink-0 overflow-hidden">
      <Collapsible open={open} onOpenChange={setOpen}>
        <CollapsibleTrigger className="w-full px-4 sm:px-5 py-2 flex items-center justify-between gap-3 text-left hover:bg-[#FEF08A]/25 transition-colors">
          <span className="flex items-center gap-2.5 min-w-0">
            <TapeTag wash="yellow" className="shrink-0" tilt={-0.6}>
              <ShieldAlert className="w-3.5 h-3.5" />
              System Prompt
            </TapeTag>
            <span className="text-[14.5px] text-muted truncate">
              Canary secret masked — see the instructions the AI starts with
            </span>
          </span>
          <span className="inline-flex items-center gap-1 font-display font-bold text-[16px] text-accent shrink-0">
            {open ? (
              <>
                Hide <ChevronUp className="w-4 h-4" />
              </>
            ) : (
              <>
                Peek <ChevronDown className="w-4 h-4" />
              </>
            )}
          </span>
        </CollapsibleTrigger>

        <CollapsiblePanel>
          <div className="px-4 sm:px-5 pb-3.5 pt-1">
            <pre className="m-0 p-3 bg-background border-2 border-ink sketch-btn-radius text-ink font-mono text-[12px] leading-relaxed whitespace-pre-wrap max-h-[220px] overflow-y-auto">
              {systemPromptPreview}
            </pre>
          </div>
        </CollapsiblePanel>
      </Collapsible>
    </div>
  );
}
