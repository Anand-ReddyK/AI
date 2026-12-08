import React, { useState } from "react";
import { ArrowRight, KeyRound, ShieldCheck } from "lucide-react";
import { Badge } from "./ui/badge.jsx";
import { Button } from "./ui/button.jsx";
import { Card, CardContent, CardHeader } from "./ui/card.jsx";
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
    <div className="paper-board min-h-full flex items-center justify-center p-6">
      <Card className="w-full max-w-[720px] bg-sheet">
        <CardHeader className="border-b border-ink/20 bg-paper/70 rounded-t-[5px]">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <Badge variant="tape" stamp className="border-ink paper-shadow-sm">
              FIG. 01 // ARCHIVAL ACCESS
            </Badge>
            <span className="font-stamp text-[11px] uppercase tracking-widest text-muted flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5 text-safe" />
              SECURITY-TRANSPARENT CONSOLE
            </span>
          </div>

          <h1 className="font-display text-2xl sm:text-[28px] font-bold text-ink tracking-tight leading-tight m-0">
            SupportOps Dispatch Desk
          </h1>
          <p className="mt-1.5 text-[13.5px] text-muted leading-relaxed m-0">
            Sign in with your account ID or email to inspect live PII masking, prompt-injection
            scoring, semantic cache hits, and tiered model routing.
          </p>
        </CardHeader>

        <CardContent className="space-y-6">
          {error && (
            <div className="bg-[#FEE2E2] border border-danger text-danger px-3.5 py-2.5 rounded-[4px] text-[13px] font-medium">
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
            <div className="flex items-center justify-between mb-2.5">
              <span className="font-stamp text-[11px] uppercase tracking-[0.1em] text-muted">
                {accountsLoading ? "Loading demo dossiers..." : "1-Click Demo Account Dossiers"}
              </span>
              <span className="font-mono text-[11px] text-muted">
                {accounts.length} {accounts.length === 1 ? "account" : "accounts"}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {accounts.map((acc, index) => (
                <button
                  key={acc.account_id}
                  type="button"
                  disabled={authLoading}
                  onClick={() => onLogin(acc.account_id)}
                  className="group text-left bg-paper border border-ink rounded-[4px] p-3.5 flex flex-col gap-2 transition-all duration-100 hover:bg-tape/15 hover:-translate-y-0.5 paper-shadow-sm disabled:opacity-55 disabled:cursor-wait"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-stamp text-[10px] text-muted uppercase tracking-wider">
                      FILE 0{index + 1}
                    </span>
                    <Badge variant={getTierBadgeVariant(acc.tier)} stamp>
                      {acc.tier}
                    </Badge>
                  </div>

                  <div>
                    <div className="font-display font-bold text-[15px] text-ink leading-snug">
                      {acc.name}
                    </div>
                    <div className="font-mono text-[11.5px] text-muted mt-0.5 break-all">
                      {acc.account_id}
                    </div>
                    <div className="text-[11.5px] text-muted/90 truncate mt-0.5">
                      {acc.email}
                    </div>
                  </div>

                  <div className="mt-auto pt-2 border-t border-ink/15 flex items-center justify-between text-[11.5px] font-mono text-ink">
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
        </CardContent>
      </Card>
    </div>
  );
}
