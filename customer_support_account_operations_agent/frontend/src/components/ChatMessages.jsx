import React, { useState } from "react";
import { ChevronDown, ChevronUp, Cpu, Lock, ShieldCheck, Wrench } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "../lib/utils.js";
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
      <CollapsibleTrigger className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-[3px] border border-ink/50 bg-paper text-[11.5px] font-mono text-muted hover:text-ink hover:border-ink transition-colors">
        <Lock className="w-3 h-3" />
        <span>Security &amp; LLM Payload</span>
        {open ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
      </CollapsibleTrigger>

      <CollapsiblePanel className="w-full max-w-full sm:max-w-[85%] mt-1.5">
        <div className="bg-paper border border-ink rounded-[4px] p-3.5 space-y-3 paper-shadow-sm text-[12.5px]">
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-x-4 gap-y-2.5">
            <div className="flex flex-col gap-0.5">
              <span className="font-stamp text-[10px] uppercase tracking-wider text-muted">
                Prompt Guard Score
              </span>
              <div>
                <Badge variant={getScoreBadgeVariant(injectionScore)} stamp>
                  {injectionScore >= 0.05 ? "BLOCK" : "SAFE"} · {injectionScore.toFixed(3)}
                </Badge>
              </div>
            </div>

            <div className="flex flex-col gap-0.5">
              <span className="font-stamp text-[10px] uppercase tracking-wider text-muted">
                Cache Mode / Sim
              </span>
              <span className="font-mono text-[12px] text-ink">
                {cacheMode} ({cacheSim})
              </span>
            </div>

            <div className="flex flex-col gap-0.5">
              <span className="font-stamp text-[10px] uppercase tracking-wider text-muted">
                Tier / Sticky
              </span>
              <span className="font-mono text-[12px] text-ink">
                {inspection.selected_tier || "—"} / {inspection.sticky_tier || "none"}
              </span>
            </div>

            <div className="flex flex-col gap-0.5">
              <span className="font-stamp text-[10px] uppercase tracking-wider text-muted">
                Selected Model
              </span>
              <span className="font-mono text-[12px] text-ink truncate">
                {inspection.selected_model || "—"}
              </span>
            </div>

            <div className="flex flex-col gap-0.5">
              <span className="font-stamp text-[10px] uppercase tracking-wider text-muted">
                Routing Latency
              </span>
              <span className="font-mono text-[12px] text-ink">
                {inspection.routing_latency_ms !== undefined
                  ? `${Number(inspection.routing_latency_ms).toFixed(1)} ms`
                  : "—"}
              </span>
            </div>

            <div className="flex flex-col gap-0.5">
              <span className="font-stamp text-[10px] uppercase tracking-wider text-muted">
                Cached Ref Used
              </span>
              <span className="font-mono text-[12px] text-ink">
                {inspection.cached_reference_used ? "Yes" : "No"}
              </span>
            </div>
          </div>

          <div className="flex flex-col gap-1 pt-2 border-t border-ink/15">
            <span className="font-stamp text-[10px] uppercase tracking-wider text-muted">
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
              <span className="font-mono text-[12px] text-muted">None detected</span>
            )}
          </div>

          <div className="flex flex-col gap-1 pt-2 border-t border-ink/15">
            <span className="font-stamp text-[10px] uppercase tracking-wider text-muted">
              Sandboxed LLM Input (&lt;untrusted_user_input&gt;)
            </span>
            <pre className="m-0 p-2.5 bg-background border border-ink/30 rounded-[3px] font-mono text-[11.5px] text-ink whitespace-pre-wrap break-words max-h-[220px] overflow-y-auto">
              {inspection.sandboxed_llm_input || "(pending...)"}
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
      className="bg-paper border border-ink/70 rounded-[4px] overflow-hidden"
    >
      <CollapsibleTrigger className="w-full px-3 py-1.5 flex items-center justify-between gap-2 text-left hover:bg-background/70 transition-colors">
        <span className="flex items-center gap-2 flex-wrap">
          <Wrench className="w-3.5 h-3.5 text-muted shrink-0" />
          <span className="font-mono text-[11.5px] font-semibold text-ink bg-background border border-ink/30 px-2 py-0.5 rounded-[3px]">
            {tc.tool}
          </span>
          {tc.status === "running" && (
            <Badge variant="ink" stamp>
              Running...
            </Badge>
          )}
          {tc.masked_for_llm && (
            <Badge variant="tape" stamp className="border-ink">
              Masked before LLM
            </Badge>
          )}
        </span>
        <span className="text-muted shrink-0">
          {open ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </span>
      </CollapsibleTrigger>

      <CollapsiblePanel>
        <div className="px-3 py-2.5 border-t border-ink/15 space-y-2.5 bg-paper">
          <div className="flex flex-col gap-1">
            <span className="font-stamp text-[10px] uppercase tracking-wider text-muted">
              Arguments
            </span>
            <pre className="m-0 p-2 bg-background border border-ink/25 rounded-[3px] font-mono text-[11.5px] text-ink whitespace-pre-wrap break-words max-h-[200px] overflow-y-auto">
              {formatJsonOrText(tc.args || {})}
            </pre>
          </div>

          {tc.output !== undefined && (
            <div className="flex flex-col gap-1">
              <span className="font-stamp text-[10px] uppercase tracking-wider text-muted">
                Output {tc.masked_for_llm ? "(Sanitized for LLM)" : ""}
              </span>
              <pre className="m-0 p-2 bg-background border border-ink/25 rounded-[3px] font-mono text-[11.5px] text-ink whitespace-pre-wrap break-words max-h-[200px] overflow-y-auto">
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
      className="bg-background/70 border border-ink/35 rounded-[4px] overflow-hidden"
    >
      <CollapsibleTrigger className="w-full px-3 py-1.5 flex items-center justify-between gap-2 text-left text-[12px] font-mono text-muted hover:text-ink hover:bg-paper/60 transition-colors">
        <span className="inline-flex items-center gap-1.5">
          <Cpu className="w-3.5 h-3.5" />
          <span>Thinking {isStreaming ? "(streaming...)" : ""}</span>
          {open ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </span>
        <span className="text-[11px]">{thinking.length} chars</span>
      </CollapsibleTrigger>

      <CollapsiblePanel>
        <div className="px-3 py-2.5 border-t border-ink/15 font-mono text-[11.5px] text-muted whitespace-pre-wrap break-words max-h-[240px] overflow-y-auto bg-paper/70">
          {thinking}
        </div>
      </CollapsiblePanel>
    </Collapsible>
  );
}

export default function ChatMessages({ turns, isStreaming }) {
  if (turns.length === 0) {
    return (
      <div className="max-w-[580px] mx-auto my-12 bg-sheet border border-ink rounded-[5px] p-7 text-center paper-shadow">
        <div className="flex justify-center mb-3">
          <Badge variant="tape" stamp className="border-ink paper-shadow-sm">
            <ShieldCheck className="w-3 h-3" />
            DISPATCH READY
          </Badge>
        </div>
        <h2 className="font-display text-xl font-bold text-ink m-0 mb-2">
          Ready for Security-Transparent Support
        </h2>
        <p className="text-[13.5px] text-muted leading-relaxed m-0">
          Send a dispatch below or select a Demo Scenario tag on the left rail to inspect live
          PII masking, prompt-injection defense, semantic caching, and tiered model routing.
        </p>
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
            {/* User Dispatch */}
            <div className="flex flex-col items-end gap-1.5">
              <div className="max-w-full sm:max-w-[82%] bg-paper border border-ink rounded-[5px] px-4 py-2.5 text-[14px] text-ink whitespace-pre-wrap break-words paper-shadow-sm">
                <div className="font-stamp text-[9.5px] uppercase tracking-[0.1em] text-muted mb-1">
                  USER DISPATCH #{idx + 1}
                </div>
                {turn.user_display}
              </div>
              <SecurityPayloadDrawer turn={turn} />
            </div>

            {/* Assistant Dispatch */}
            <div className="flex flex-col items-start">
              <div
                className={cn(
                  "w-full sm:max-w-[92%] border rounded-[5px] px-4 py-3.5 flex flex-col gap-3 paper-shadow",
                  blocked
                    ? "bg-[#FEF2F2] border-danger"
                    : "bg-sheet border-ink"
                )}
              >
                <ThinkingBlock thinking={turn.thinking} isStreaming={turnStreaming} />

                {Array.isArray(turn.tool_calls) && turn.tool_calls.length > 0 && (
                  <div className="flex flex-col gap-1.5">
                    {turn.tool_calls.map((tc, tcIdx) => (
                      <ToolCallSnippet
                        key={tc.run_id || `${tc.tool}-${tcIdx}`}
                        tc={tc}
                      />
                    ))}
                  </div>
                )}

                <div className="text-[14px] text-ink break-words leading-relaxed">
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
                    <span className="font-mono text-[12.5px] text-muted">
                      Processing dispatch...
                    </span>
                  )}
                </div>

                {(!turnStreaming || telemetry.selected_tier || inspection.selected_tier) && (
                  <div className="flex flex-wrap items-center gap-2.5 pt-2 border-t border-ink/15 text-[11.5px] font-mono text-muted">
                    <Badge variant={modeBadge.variant} stamp>
                      {modeBadge.label}
                    </Badge>
                    {modelName && <span className="text-ink/80">{modelName}</span>}
                    {latencyMs !== undefined && (
                      <span className="ml-auto">{Number(latencyMs).toFixed(0)} ms</span>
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
