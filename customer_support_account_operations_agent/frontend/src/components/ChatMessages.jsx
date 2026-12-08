import React, { useState } from "react";
import { ChevronDown, ChevronUp, Cpu, Lock, Wrench } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "../lib/utils.js";
import { MarginNote, SketchUnderline, TapeTag } from "./CollagePrimitives.jsx";
import { Badge } from "./ui/badge.jsx";
import { Collapsible, CollapsiblePanel, CollapsibleTrigger } from "./ui/collapsible.jsx";

const MARKDOWN_COMPONENTS = {
  table: ({ children }) => (
    <div className="markdown-table-wrap">
      <table>{children}</table>
    </div>
  ),
  a: ({ href, children, ...props }) => (
    <a href={href} target="_blank" rel="noopener noreferrer" {...props}>
      {children}
    </a>
  ),
};

function formatJsonOrText(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}

function normalizePiiEntities(entities) {
  if (!entities) return [];
  if (Array.isArray(entities)) {
    return entities.map((item) => String(item));
  }
  if (typeof entities === "object") {
    return Object.entries(entities).map(([key, count]) =>
      typeof count === "number" ? `${key} ×${count}` : `${key}: ${String(count)}`
    );
  }
  return [];
}

function getScoreBadgeVariant(score) {
  if (score >= 0.05) return "danger";
  if (score > 0.01) return "warn";
  return "safe";
}

function getTelemetryModeBadge(turn) {
  const inspection = turn.turn_inspection || {};
  const telemetry = turn.telemetry || {};
  const blocked = Boolean(telemetry.security_blocked || inspection.security_blocked);
  if (blocked) return { label: "BLOCKED", variant: "danger" };

  const tier = (telemetry.selected_tier || inspection.selected_tier || "").toUpperCase();
  const cacheHit = Boolean(telemetry.cache_hit || inspection.cache_mode === "DIRECT_HIT");
  if (tier === "CACHE" || cacheHit) return { label: "CACHE", variant: "safe" };
  if (tier === "REASONING") return { label: "REASONING", variant: "tape" };
  if (tier === "FAST") return { label: "FAST", variant: "ink" };
  return { label: tier || "PENDING", variant: "muted" };
}

function SecurityPayloadDrawer({ turn }) {
  const [open, setOpen] = useState(false);
  const inspection = turn.turn_inspection || {};
  const piiBadges = normalizePiiEntities(inspection.pii_entities_masked);
  const injectionScore = Number(inspection.injection_score ?? 0);
  const cacheMode = inspection.cache_mode || "—";
  const cacheSim =
    inspection.cache_similarity !== undefined
      ? Number(inspection.cache_similarity).toFixed(3)
      : "—";

  return (
    <Collapsible open={open} onOpenChange={setOpen} className="flex flex-col items-end">
      <CollapsibleTrigger className="inline-flex items-center gap-1.5 px-3 py-1 sketch-btn-radius bg-[#FEF08A]/70 border-[1.5px] border-ink text-ink font-display font-bold text-[15px] sketch-shadow-sm hover:bg-[#FEF08A] transition-all -rotate-[0.5deg]">
        <Lock className="w-3.5 h-3.5" />
        <span>What the AI saw</span>
        {open ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
      </CollapsibleTrigger>

      <CollapsiblePanel className="w-full max-w-full sm:max-w-[85%] mt-2">
        <div className="sketch-box bg-paper p-4 space-y-3 text-[14.5px]">
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-x-4 gap-y-3">
            <div className="flex flex-col gap-0.5">
              <span className="font-display font-bold text-[15px] text-muted">
                Prompt Guard Score
              </span>
              <div>
                <Badge variant={getScoreBadgeVariant(injectionScore)} stamp className="tabular-nums">
                  {injectionScore >= 0.05 ? "BLOCK" : "SAFE"} · {injectionScore.toFixed(3)}
                </Badge>
              </div>
            </div>

            <div className="flex flex-col gap-0.5">
              <span className="font-display font-bold text-[15px] text-muted">
                Cache Mode / Sim
              </span>
              <span className="font-mono text-[12.5px] text-ink tabular-nums">
                {cacheMode} ({cacheSim})
              </span>
            </div>

            <div className="flex flex-col gap-0.5">
              <span className="font-display font-bold text-[15px] text-muted">
                Tier / Sticky
              </span>
              <span className="font-mono text-[12.5px] text-ink">
                {inspection.selected_tier || "—"} / {inspection.sticky_tier || "none"}
              </span>
            </div>

            <div className="flex flex-col gap-0.5">
              <span className="font-display font-bold text-[15px] text-muted">
                Selected Model
              </span>
              <span className="font-mono text-[12.5px] text-ink truncate">
                {inspection.selected_model || "—"}
              </span>
            </div>

            <div className="flex flex-col gap-0.5">
              <span className="font-display font-bold text-[15px] text-muted">
                Routing Latency
              </span>
              <span className="font-mono text-[12.5px] text-ink tabular-nums">
                {inspection.routing_latency_ms !== undefined
                  ? `${Number(inspection.routing_latency_ms).toFixed(1)} ms`
                  : "—"}
              </span>
            </div>

            <div className="flex flex-col gap-0.5">
              <span className="font-display font-bold text-[15px] text-muted">
                Cached Ref Used
              </span>
              <span className="font-mono text-[12.5px] text-ink">
                {inspection.cached_reference_used ? "Yes" : "No"}
              </span>
            </div>
          </div>

          <div className="flex flex-col gap-1 pt-2 border-t-2 border-dashed border-ink/20">
            <span className="font-display font-bold text-[15px] text-muted">
              PII Entities Masked
            </span>
            {piiBadges.length > 0 ? (
              <div className="flex flex-wrap gap-1.5">
                {piiBadges.map((b) => (
                  <Badge key={b} variant="warn" stamp>
                    {b}
                  </Badge>
                ))}
              </div>
            ) : (
              <span className="font-mono text-[12.5px] text-muted">None detected</span>
            )}
          </div>

          <div className="flex flex-col gap-1 pt-2 border-t-2 border-dashed border-ink/20">
            <span className="font-display font-bold text-[15px] text-muted">
              {inspection.cached_reference_used
                ? "Payload Sent to LLM (<untrusted_user_input> + <cached_reference>)"
                : "Sandboxed LLM Input (<untrusted_user_input>)"}
            </span>
            <pre className="m-0 p-2.5 bg-background border-[1.5px] border-ink sketch-btn-radius font-mono text-[12px] text-ink whitespace-pre-wrap break-words max-h-[220px] overflow-y-auto">
              {inspection.effective_llm_input || inspection.sandboxed_llm_input || "(pending...)"}
            </pre>
          </div>
        </div>
      </CollapsiblePanel>
    </Collapsible>
  );
}

function ToolCallSnippet({ tc }) {
  const [open, setOpen] = useState(false);

  return (
    <Collapsible
      open={open}
      onOpenChange={setOpen}
      className="bg-[#BFDBFE]/25 border-[1.5px] border-ink sketch-btn-radius overflow-hidden"
    >
      <CollapsibleTrigger className="w-full px-3 py-1.5 flex items-center justify-between gap-2 text-left hover:bg-[#BFDBFE]/40 transition-colors">
        <span className="flex items-center gap-2 flex-wrap">
          <Wrench className="w-3.5 h-3.5 text-ink shrink-0" />
          <span className="font-mono text-[12px] font-semibold text-ink bg-paper border-[1.5px] border-ink px-2 py-0.5 sketch-btn-radius">
            {tc.tool}
          </span>
          {tc.status === "running" && (
            <Badge variant="ink" stamp>
              Running...
            </Badge>
          )}
          {tc.masked_for_llm && (
            <TapeTag wash="yellow" tilt={-0.5} className="text-[13px] px-2 py-0.5">
              Masked before LLM
            </TapeTag>
          )}
        </span>
        <span className="text-ink shrink-0">
          {open ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </span>
      </CollapsibleTrigger>

      <CollapsiblePanel>
        <div className="px-3 py-2.5 border-t-2 border-dashed border-ink/25 space-y-2.5 bg-paper">
          <div className="flex flex-col gap-1">
            <span className="font-display font-bold text-[15px] text-muted">
              Arguments
            </span>
            <pre className="m-0 p-2 bg-background border-[1.5px] border-ink/60 sketch-btn-radius font-mono text-[12px] text-ink whitespace-pre-wrap break-words max-h-[200px] overflow-y-auto">
              {formatJsonOrText(tc.args || {})}
            </pre>
          </div>

          {tc.output !== undefined && (
            <div className="flex flex-col gap-1">
              <span className="font-display font-bold text-[15px] text-muted">
                Output {tc.masked_for_llm ? "(Sanitized for LLM)" : ""}
              </span>
              <pre className="m-0 p-2 bg-background border-[1.5px] border-ink/60 sketch-btn-radius font-mono text-[12px] text-ink whitespace-pre-wrap break-words max-h-[200px] overflow-y-auto">
                {formatJsonOrText(tc.output)}
              </pre>
            </div>
          )}
        </div>
      </CollapsiblePanel>
    </Collapsible>
  );
}

function ThinkingBlock({ thinking, isStreaming }) {
  const [open, setOpen] = useState(false);

  if (!thinking) return null;

  return (
    <Collapsible
      open={open}
      onOpenChange={setOpen}
      className="bg-sheet border-[1.5px] border-dashed border-ink/50 sketch-btn-radius overflow-hidden"
    >
      <CollapsibleTrigger className="w-full px-3 py-1.5 flex items-center justify-between gap-2 text-left text-[14px] text-muted hover:text-ink hover:bg-[#FEF08A]/25 transition-colors">
        <span className="inline-flex items-center gap-2">
          <TapeTag wash="yellow" tilt={-0.4} className="text-[13.5px] px-2 py-0.5">
            <Cpu className="w-3.5 h-3.5" />
            Thinking {isStreaming ? "(live...)" : ""}
          </TapeTag>
          {open ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </span>
        <span className="font-mono text-[11.5px] tabular-nums">{thinking.length} chars</span>
      </CollapsibleTrigger>

      <CollapsiblePanel>
        <div className="px-3 py-2.5 border-t border-dashed border-ink/25 font-mono text-[12px] text-muted whitespace-pre-wrap break-words max-h-[240px] overflow-y-auto bg-paper">
          {thinking}
        </div>
      </CollapsiblePanel>
    </Collapsible>
  );
}

export default function ChatMessages({ turns, isStreaming }) {
  if (turns.length === 0) {
    return (
      <div className="max-w-[700px] mx-auto my-6 sm:my-10 flex flex-col gap-5 px-1">
        <div className="sketch-box-alt p-6 sm:p-7 -rotate-[0.3deg]">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
            <TapeTag wash="yellow" tilt={-1}>
              Quick Guide
            </TapeTag>
            <MarginNote tilt={1}>← pick a scenario or type below!</MarginNote>
          </div>

          <h2 className="font-display text-3xl sm:text-[34px] font-bold text-ink leading-tight m-0">
            Here&apos;s how it works{" "}
            <span className="text-accent relative inline-block">
              (it&apos;s pretty simple)
              <SketchUnderline className="absolute left-0 -bottom-1 w-full" />
            </span>
          </h2>

          <p className="mt-3 text-[16px] text-muted leading-relaxed m-0">
            Send a message below or click any scenario on the left to watch all 3 security &amp;
            routing layers run in real time:
          </p>

          <div className="mt-5 grid grid-cols-1 sm:grid-cols-3 gap-3.5">
            <div className="bg-[#FEF08A]/40 border-2 border-ink sketch-btn-radius p-3.5 -rotate-[0.6deg]">
              <div className="font-display font-bold text-[19px] text-ink mb-1">
                1. Guard &amp; PII
              </div>
              <div className="text-[14.5px] text-ink/90 leading-snug">
                Catches prompt injections &amp; masks personal info before the LLM sees it.
              </div>
            </div>

            <div className="bg-[#BFDBFE]/40 border-2 border-ink sketch-btn-radius p-3.5 rotate-[0.5deg]">
              <div className="font-display font-bold text-[19px] text-ink mb-1">
                2. Smart Cache
              </div>
              <div className="text-[14.5px] text-ink/90 leading-snug">
                Matches paraphrases instantly &amp; routes between Fast and Reasoning models.
              </div>
            </div>

            <div className="bg-[#BBF7D0]/40 border-2 border-ink sketch-btn-radius p-3.5 -rotate-[0.4deg]">
              <div className="font-display font-bold text-[19px] text-ink mb-1">
                3. Tool Boundary
              </div>
              <div className="text-[14.5px] text-ink/90 leading-snug">
                Locks account tools to your session &amp; redacts secrets from outputs.
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-[880px] mx-auto flex flex-col gap-6">
      {turns.map((turn, idx) => {
        const isLast = idx === turns.length - 1;
        const turnStreaming = Boolean(isStreaming && isLast && turn.streaming);
        const inspection = turn.turn_inspection || {};
        const telemetry = turn.telemetry || {};
        const blocked = Boolean(
          telemetry.security_blocked || inspection.security_blocked
        );
        const modeBadge = getTelemetryModeBadge(turn);
        const modelName = telemetry.selected_model || inspection.selected_model || "";
        const latencyMs = telemetry.total_latency_ms;

        return (
          <div key={turn.id || `turn-${idx}`} className="flex flex-col gap-3">
            {/* User Message */}
            <div className="flex flex-col items-end gap-1.5">
              <div className="max-w-full sm:max-w-[80%] bg-[#FEF08A]/40 border-2 border-ink sketch-btn-radius sketch-shadow-sm px-4 py-3 text-[16px] text-ink whitespace-pre-wrap break-words">
                <div className="font-display font-bold text-[15px] text-muted mb-0.5 tabular-nums">
                  You · #{idx + 1}
                </div>
                {turn.user_display}
              </div>
              <SecurityPayloadDrawer turn={turn} />
            </div>

            {/* Assistant Message */}
            <div className="flex flex-col items-start">
              <div
                className={cn(
                  "w-full sm:max-w-[92%] sketch-btn-radius px-4 py-3.5 flex flex-col gap-3 sketch-shadow-sm bg-paper",
                  blocked
                    ? "border-2 border-danger bg-[#FECDD3]/25"
                    : "border-2 border-ink"
                )}
              >
                {blocked && (
                  <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b-2 border-dashed border-danger/35">
                    <Badge
                      variant="danger"
                      stamp
                      className="font-bold"
                    >
                      BLOCKED · OWASP LLM01
                    </Badge>
                    <span className="font-display font-bold text-[16px] text-danger">
                      Injection guard stepped in!
                    </span>
                  </div>
                )}

                <ThinkingBlock thinking={turn.thinking} isStreaming={turnStreaming} />

                {Array.isArray(turn.tool_calls) && turn.tool_calls.length > 0 && (
                  <div className="flex flex-col gap-2">
                    {turn.tool_calls.map((tc, tcIdx) => (
                      <ToolCallSnippet
                        key={tc.run_id || `${tc.tool}-${tcIdx}`}
                        tc={tc}
                      />
                    ))}
                  </div>
                )}

                <div className="text-[16px] text-ink break-words leading-relaxed">
                  {turn.assistant_display && (
                    <div className="markdown-body">
                      <ReactMarkdown
                        remarkPlugins={[remarkGfm]}
                        components={MARKDOWN_COMPONENTS}
                      >
                        {turn.assistant_display}
                      </ReactMarkdown>
                    </div>
                  )}
                  {turnStreaming && <span className="streaming-cursor" />}
                  {turnStreaming && !turn.assistant_display && !turn.thinking && (
                    <span className="font-display font-semibold text-[17px] text-muted">
                      Jotting down an answer...
                    </span>
                  )}
                </div>

                {(!turnStreaming || telemetry.selected_tier || inspection.selected_tier) && (
                  <div className="flex flex-wrap items-center gap-2.5 pt-2 border-t-2 border-dashed border-ink/20 text-[12px] font-mono text-muted">
                    <Badge variant={modeBadge.variant} stamp>
                      {modeBadge.label}
                    </Badge>
                    {modelName && <span className="text-ink font-medium">{modelName}</span>}
                    {latencyMs !== undefined && (
                      <span className="ml-auto tabular-nums">{Number(latencyMs).toFixed(0)} ms</span>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
