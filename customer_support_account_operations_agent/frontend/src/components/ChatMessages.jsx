import React, { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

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

function getScorePillClass(score) {
  if (score >= 0.05) return "pill pill-red";
  if (score > 0.01) return "pill pill-amber";
  return "pill pill-green";
}

function getTelemetryModeBadge(turn) {
  const inspection = turn.turn_inspection || {};
  const telemetry = turn.telemetry || {};
  const blocked = Boolean(telemetry.security_blocked || inspection.security_blocked);
  if (blocked) return { label: "BLOCKED", cls: "pill pill-red" };

  const tier = (telemetry.selected_tier || inspection.selected_tier || "").toUpperCase();
  const cacheHit = Boolean(telemetry.cache_hit || inspection.cache_mode === "DIRECT_HIT");
  if (tier === "CACHE" || cacheHit) return { label: "CACHE", cls: "pill pill-green" };
  if (tier === "REASONING") return { label: "REASONING", cls: "pill pill-indigo" };
  if (tier === "FAST") return { label: "FAST", cls: "pill pill-blue" };
  return { label: tier || "PENDING", cls: "pill pill-slate" };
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
    <>
      <button
        type="button"
        className="payload-toggle"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
      >
        Security &amp; LLM Payload {open ? "▴" : "▾"}
      </button>

      {open && (
        <div className="security-panel">
          <div className="security-kv-grid">
            <div className="kv-item">
              <span className="kv-label">Injection Score</span>
              <span className="kv-value">
                <span className={getScorePillClass(injectionScore)}>
                  {injectionScore.toFixed(3)}
                </span>
              </span>
            </div>
            <div className="kv-item">
              <span className="kv-label">Cache Mode / Similarity</span>
              <span className="kv-value">
                {cacheMode} ({cacheSim})
              </span>
            </div>
            <div className="kv-item">
              <span className="kv-label">Tier / Sticky</span>
              <span className="kv-value">
                {inspection.selected_tier || "—"} / {inspection.sticky_tier || "none"}
              </span>
            </div>
            <div className="kv-item">
              <span className="kv-label">Selected Model</span>
              <span className="kv-value">{inspection.selected_model || "—"}</span>
            </div>
            <div className="kv-item">
              <span className="kv-label">Routing Latency</span>
              <span className="kv-value">
                {inspection.routing_latency_ms !== undefined
                  ? `${Number(inspection.routing_latency_ms).toFixed(1)} ms`
                  : "—"}
              </span>
            </div>
            <div className="kv-item">
              <span className="kv-label">Cached Reference Used</span>
              <span className="kv-value">
                {inspection.cached_reference_used ? "Yes" : "No"}
              </span>
            </div>
          </div>

          <div className="kv-item">
            <span className="kv-label">PII Entities Masked</span>
            {piiBadges.length > 0 ? (
              <div className="badge-row">
                {piiBadges.map((b) => (
                  <span key={b} className="pill pill-amber">
                    {b}
                  </span>
                ))}
              </div>
            ) : (
              <span className="kv-value">None detected</span>
            )}
          </div>

          <div className="kv-item">
            <span className="kv-label">Sandboxed LLM Input (&lt;untrusted_user_input&gt;)</span>
            <pre className="code-block">
              {inspection.sandboxed_llm_input || "(pending...)"}
            </pre>
          </div>
        </div>
      )}
    </>
  );
}

function ToolCallSnippet({ tc }) {
  const [open, setOpen] = useState(false);

  return (
    <div className="tool-snippet">
      <button
        type="button"
        className="tool-snippet-header"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
      >
        <span className="tool-snippet-left">
          <span className="tool-name-pill">{tc.tool}</span>
          {tc.status === "running" && <span className="pill pill-blue">Running...</span>}
          {tc.masked_for_llm && (
            <span className="pill pill-amber">Masked before LLM</span>
          )}
        </span>
        <span style={{ color: "var(--text-muted)" }}>{open ? "▴" : "▾"}</span>
      </button>

      {open && (
        <div className="tool-snippet-body">
          <div className="kv-item">
            <span className="kv-label">Arguments</span>
            <pre className="code-block">{formatJsonOrText(tc.args || {})}</pre>
          </div>
          {tc.output !== undefined && (
            <div className="kv-item">
              <span className="kv-label">
                Output {tc.masked_for_llm ? "(Sanitized for LLM)" : ""}
              </span>
              <pre className="code-block">{formatJsonOrText(tc.output)}</pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function ThinkingBlock({ thinking, isStreaming }) {
  const [open, setOpen] = useState(false);

  if (!thinking) return null;

  return (
    <div className="thinking-box">
      <button
        type="button"
        className="thinking-toggle"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
      >
        <span>
          Thinking {isStreaming ? "(streaming...)" : ""} {open ? "▴" : "▾"}
        </span>
        <span>{thinking.length} chars</span>
      </button>
      {open && <div className="thinking-content">{thinking}</div>}
    </div>
  );
}

export default function ChatMessages({ turns, isStreaming }) {
  if (turns.length === 0) {
    return (
      <div className="welcome-empty">
        <h2>Ready for Security-Transparent Support</h2>
        <p>
          Send a message or click a Demo Scenario chip on the left to observe real-time PII
          masking, prompt-injection defense, semantic caching, and tiered model routing.
        </p>
      </div>
    );
  }

  return (
    <div className="chat-container">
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
          <div key={turn.id || `turn-${idx}`} className="turn-group">
            <div className="user-row">
              <div className="user-bubble">{turn.user_display}</div>
              <SecurityPayloadDrawer turn={turn} />
            </div>

            <div className="assistant-row">
              <div className={`assistant-card ${blocked ? "blocked" : ""}`}>
                <ThinkingBlock thinking={turn.thinking} isStreaming={turnStreaming} />

                {Array.isArray(turn.tool_calls) && turn.tool_calls.length > 0 && (
                  <div className="tools-stack">
                    {turn.tool_calls.map((tc, tcIdx) => (
                      <ToolCallSnippet
                        key={tc.run_id || `${tc.tool}-${tcIdx}`}
                        tc={tc}
                      />
                    ))}
                  </div>
                )}

                <div className="assistant-text">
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
                    <span style={{ color: "var(--text-muted)" }}>Processing turn...</span>
                  )}
                </div>

                {(!turnStreaming || telemetry.selected_tier || inspection.selected_tier) && (
                  <div className="telemetry-footer">
                    <span className={modeBadge.cls}>{modeBadge.label}</span>
                    {modelName && <span>{modelName}</span>}
                    {latencyMs !== undefined && <span>{Number(latencyMs).toFixed(0)} ms</span>}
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
