import React, { useState } from "react";
import { ChevronDown, ChevronUp, Cpu, Lock, ShieldCheck, Wrench } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "../lib/utils.js";
import { RansomWord, TapeTag, TornTitleCard } from "./CollagePrimitives.jsx";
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
      <CollapsibleTrigger className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-[2px] bg-tape text-ink font-stamp text-[11px] uppercase tracking-[0.06em] paper-shadow-sm hover:bg-tape-hover transition-colors -rotate-[0.6deg]">
        <Lock className="w-3 h-3" />
        <span>Security &amp; LLM Payload</span>
        {open ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
      </CollapsibleTrigger>

      <CollapsiblePanel className="w-full max-w-full sm:max-w-[85%] mt-2">
        <div className="bg-paper border border-ink/16 rounded-[5px] p-3.5 space-y-3 paper-shadow-sm text-[12.5px]">
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-x-4 gap-y-2.5">
            <div className="flex flex-col gap-0.5">
              <span className="font-stamp text-[10px] uppercase tracking-wider text-muted">
                Prompt Guard Score
              </span>
              <div>
                <Badge variant={getScoreBadgeVariant(injectionScore)} stamp className="tabular-nums">
                  {injectionScore >= 0.05 ? "BLOCK" : "SAFE"} · {injectionScore.toFixed(3)}
                </Badge>
              </div>
            </div>

            <div className="flex flex-col gap-0.5">
              <span className="font-stamp text-[10px] uppercase tracking-wider text-muted">
                Cache Mode / Sim
              </span>
              <span className="font-mono text-[12px] text-ink tabular-nums">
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
              <span className="font-mono text-[12px] text-ink tabular-nums">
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
      className="bg-sheet/70 border border-ink/18 rounded-[4px] overflow-hidden"
    >
      <CollapsibleTrigger className="w-full px-3 py-1.5 flex items-center justify-between gap-2 text-left hover:bg-background/70 transition-colors">
        <span className="flex items-center gap-2 flex-wrap">
          <Wrench className="w-3.5 h-3.5 text-muted shrink-0" />
          <span className="font-mono text-[11.5px] font-semibold text-ink bg-paper border border-ink/20 px-2 py-0.5 rounded-[3px]">
            {tc.tool}
          </span>
          {tc.status === "running" && (
            <Badge variant="ink" stamp>
              Running...
            </Badge>
          )}
          {tc.masked_for_llm && (
            <TapeTag tilt={-0.6} className="text-[10px] px-2 py-0.5">
              Masked before LLM
            </TapeTag>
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
      className="bg-sheet/70 border border-ink/18 rounded-[4px] overflow-hidden"
    >
      <CollapsibleTrigger className="w-full px-3 py-1.5 flex items-center justify-between gap-2 text-left text-[12px] font-mono text-muted hover:text-ink hover:bg-paper/60 transition-colors">
        <span className="inline-flex items-center gap-2">
          <TapeTag tilt={-0.5} className="text-[10px] px-2 py-0.5">
            <Cpu className="w-3 h-3" />
            Thinking {isStreaming ? "(streaming...)" : ""}
          </TapeTag>
          {open ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </span>
        <span className="text-[11px] tabular-nums">{thinking.length} chars</span>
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
      <div className="max-w-[660px] mx-auto my-6 sm:my-10 flex flex-col gap-5">
        <TornTitleCard fig="FIG. 02" subtitle="DISPATCH BRIEFING">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <h2 className="font-display text-2xl sm:text-[26px] font-bold text-ink tracking-[-0.02em] leading-tight m-0">
              Security-Transparent Support
            </h2>
            <RansomWord text="S H I E L D" size="md" />
          </div>
          <p className="mt-3 text-[13.5px] text-muted leading-relaxed m-0">
            Send a dispatch below or pick a Demo Scenario from the left ledger to inspect the
            live 3-layer defense and semantic cache pipeline:
          </p>
          <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-[12px]">
            <div className="bg-paper border border-ink/15 rounded-[4px] p-2.5">
              <div className="font-stamp text-[10.5px] uppercase tracking-wider text-ink mb-1">
                01 · Guard &amp; PII
              </div>
              <div className="text-muted leading-snug">
                Prompt-injection scoring &amp; entity masking before the LLM.
              </div>
            </div>
            <div className="bg-paper border border-ink/15 rounded-[4px] p-2.5">
              <div className="font-stamp text-[10.5px] uppercase tracking-wider text-ink mb-1">
                02 · Semantic Cache
              </div>
              <div className="text-muted leading-snug">
                Paraphrase vector lookup &amp; Fast vs. Reasoning tier routing.
              </div>
            </div>
            <div className="bg-paper border border-ink/15 rounded-[4px] p-2.5">
              <div className="font-stamp text-[10.5px] uppercase tracking-wider text-ink mb-1">
                03 · Tool Boundary
              </div>
              <div className="text-muted leading-snug">
                JWT-scoped account access &amp; sanitized tool outputs.
              </div>
            </div>
          </div>
        </TornTitleCard>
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
              <div className="max-w-full sm:max-w-[82%] bg-sheet border border-ink/16 rounded-[5px] px-4 py-2.5 text-[14px] text-ink whitespace-pre-wrap break-words paper-shadow-sm">
                <div className="font-stamp text-[9.5px] uppercase tracking-[0.1em] text-muted mb-1 tabular-nums">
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
                  "w-full sm:max-w-[92%] rounded-[5px] px-4 py-3.5 flex flex-col gap-3 paper-shadow bg-paper",
                  blocked
                    ? "border-[1.5px] border-danger"
                    : "border border-ink/16"
                )}
              >
                {blocked && (
                  <div className="flex items-center justify-between gap-2 pb-2 border-b border-danger/20">
                    <Badge
                      variant="danger"
                      stamp
                      className="bg-paper border-[1.5px] border-danger text-danger font-bold tracking-[0.08em]"
                    >
                      BLOCKED // OWASP LLM01
                    </Badge>
                    <span className="font-mono text-[10.5px] text-danger uppercase tracking-wider">
                      Injection Guard Triggered
                    </span>
                  </div>
                )}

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
