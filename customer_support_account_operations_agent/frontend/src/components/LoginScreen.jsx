import React, { useState } from "react";
import { ArrowRight, KeyRound, ShieldCheck } from "lucide-react";
import CartographicBackdrop from "./CartographicBackdrop.jsx";
import { RansomWord, TapeTag, TornTitleCard } from "./CollagePrimitives.jsx";
import { Badge } from "./ui/badge.jsx";
import { Button } from "./ui/button.jsx";
import { Input } from "./ui/input.jsx";

function getTierBadgeVariant(tier) {
  const normalized = (tier || "").toLowerCase();
  if (normalized === "enterprise") return "tape";
  if (normalized === "pro") return "ink";
  return "paper";
}

export default function LoginScreen({
  accounts,
  accountsLoading,
  authLoading,
  error,
  onLogin,
}) {
  const [identifier, setIdentifier] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();
    const trimmed = identifier.trim();
    if (!trimmed || authLoading) return;
    onLogin(trimmed);
  };

  return (
    <div className="relative min-h-full w-full flex flex-col justify-center px-4 py-8 sm:px-8 overflow-y-auto">
      <CartographicBackdrop variant="hero" />

      <div className="relative z-10 w-full max-w-[820px] mx-auto flex flex-col gap-6">
        {/* Top-left Torn-Paper FIG. 01 Title Card + RansomWord Focal Stamp */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <TornTitleCard
            fig="FIG. 01"
            subtitle="ARCHIVAL ACCESS"
            className="w-full md:max-w-[440px]"
          >
            <h1 className="font-display text-3xl sm:text-[38px] font-bold text-ink tracking-[-0.025em] leading-[1.06] m-0">
              Account
              <br />
              Operations.
            </h1>
            <p className="mt-2.5 text-[13.5px] text-muted leading-relaxed m-0 max-w-[38ch]">
              Sign in with an account ID or email to inspect live PII masking, prompt-injection
              scoring, semantic caching, and tiered model routing.
            </p>
          </TornTitleCard>

          <div className="flex flex-col items-start md:items-end gap-2 pb-1">
            <RansomWord text="S E C U R E" size="lg" />
            <span className="inline-flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-[0.08em] text-ink/75 bg-paper/90 px-2.5 py-1 rounded-[3px] border border-ink/15 paper-shadow-sm">
              <ShieldCheck className="w-3.5 h-3.5 text-safe" />
              3-Layer Guardrails Active
            </span>
          </div>
        </div>

        {/* Floating Paper Dossier Sheet */}
        <section className="paper-sheet rounded-[6px] p-5 sm:p-6 space-y-6">
          {error && (
            <div className="bg-[#FEE2E2] border border-danger/50 text-danger px-3.5 py-2.5 rounded-[4px] text-[13px] font-medium">
              {error}
            </div>
          )}

          <form className="flex flex-col sm:flex-row gap-2.5" onSubmit={handleSubmit}>
            <div className="relative flex-1">
              <Input
                type="text"
                placeholder="Enter account_id (e.g. acc_pro_202) or email..."
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                disabled={authLoading}
                autoFocus
              />
            </div>
            <Button
              type="submit"
              variant="primary"
              disabled={authLoading || !identifier.trim()}
              className="sm:w-auto w-full shrink-0"
            >
              <span>{authLoading ? "Signing in..." : "Open Dossier"}</span>
              <ArrowRight className="w-4 h-4" />
            </Button>
          </form>

          <div>
            <div className="flex items-center justify-between mb-3">
              <TapeTag tilt={-0.5}>
                {accountsLoading ? "Loading Dossiers..." : "1-Click Demo Dossiers"}
              </TapeTag>
              <span className="font-mono text-[11px] text-muted tabular-nums">
                {accounts.length} {accounts.length === 1 ? "account" : "accounts"}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
              {accounts.map((acc, index) => (
                <button
                  key={acc.account_id}
                  type="button"
                  disabled={authLoading}
                  onClick={() => onLogin(acc.account_id)}
                  className="group text-left bg-paper border border-ink/16 rounded-[5px] p-3.5 flex flex-col gap-2 transition-all duration-150 hover:bg-tape/15 hover:-translate-y-0.5 paper-shadow-sm disabled:opacity-55 disabled:cursor-wait"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[10.5px] text-muted uppercase tracking-wider tabular-nums">
                      FILE 0{index + 1}
                    </span>
                    <Badge variant={getTierBadgeVariant(acc.tier)} stamp>
                      {acc.tier}
                    </Badge>
                  </div>

                  <div>
                    <div className="font-display font-bold text-[15.5px] text-ink leading-snug">
                      {acc.name}
                    </div>
                    <div className="font-mono text-[11.5px] text-muted mt-0.5 break-all">
                      {acc.account_id}
                    </div>
                    <div className="text-[11.5px] text-muted truncate mt-0.5">
                      {acc.email}
                    </div>
                  </div>

                  <div className="mt-auto pt-2.5 border-t border-ink/12 flex items-center justify-between text-[11.5px] font-mono text-ink tabular-nums">
                    <span className="font-semibold">${Number(acc.balance_usd).toFixed(2)}</span>
                    <span className="inline-flex items-center gap-1 text-muted">
                      <KeyRound className="w-3 h-3" />
                      {acc.masked_api_key}
                    </span>
                  </div>
                </button>
              ))}
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
