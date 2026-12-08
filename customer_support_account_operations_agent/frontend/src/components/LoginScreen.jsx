import React, { useState } from "react";
import { ArrowRight, KeyRound, ShieldCheck, Sparkles } from "lucide-react";
import CartographicBackdrop from "./CartographicBackdrop.jsx";
import { MarginNote, SketchArrow, SketchUnderline, TapeTag } from "./CollagePrimitives.jsx";
import PaletteSwitcher from "./PaletteSwitcher.jsx";
import { Badge } from "./ui/badge.jsx";
import { Button } from "./ui/button.jsx";
import { Input } from "./ui/input.jsx";

function getTierBadgeVariant(tier) {
  const normalized = (tier || "").toLowerCase();
  if (normalized === "enterprise") return "tape";
  if (normalized === "pro") return "ink";
  return "paper";
}

const CARD_TILTS = ["-rotate-[0.6deg]", "rotate-[0.5deg]", "-rotate-[0.4deg]"];
const CARD_WASHES = [
  "hover:bg-[#FEF08A]/35",
  "hover:bg-[#BFDBFE]/35",
  "hover:bg-[#BBF7D0]/35",
];

export default function LoginScreen({
  accounts,
  accountsLoading,
  authLoading,
  error,
  onLogin,
  palette,
  onPaletteChange,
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

      <div className="relative z-10 w-full max-w-[860px] mx-auto flex flex-col gap-6">
        {/* Top Color Palette Switcher */}
        <div className="flex justify-start sm:justify-end">
          <PaletteSwitcher palette={palette} onChange={onPaletteChange} />
        </div>

        {/* Asymmetric Sketch Hero */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-5 px-1">
          <div className="max-w-[520px]">
            <div className="inline-flex items-center gap-2 mb-2">
              <TapeTag wash="yellow" tilt={-1.2}>
                <Sparkles className="w-3.5 h-3.5" />
                SupportOps Sandbox
              </TapeTag>
              <MarginNote tilt={1.2}>← here's how it works!</MarginNote>
            </div>

            <h1 className="font-display text-4xl sm:text-[48px] font-bold text-ink leading-[1.02] m-0">
              Account Operations,
              <br />
              <span className="relative inline-block">
                Sketched Out.
                <SketchUnderline className="absolute left-0 -bottom-1.5 w-full" />
              </span>
            </h1>

            <p className="mt-4 text-[16.5px] text-muted leading-relaxed m-0 max-w-[46ch]">
              Sign in with an account ID or email to watch live PII masking, prompt-injection
              checks, semantic caching, and smart model routing in action.
            </p>
          </div>

          <div className="flex flex-col items-start md:items-end gap-2 shrink-0 pb-1">
            <div className="inline-flex items-center gap-2 px-3.5 py-2 bg-[#BBF7D0]/65 border-2 border-ink sketch-btn-radius sketch-shadow-sm rotate-[1.2deg]">
              <ShieldCheck className="w-4 h-4 text-safe shrink-0" />
              <span className="font-display font-bold text-[17px] text-ink">
                3-Layer Guardrails Active
              </span>
            </div>
            <span className="font-display text-[15px] text-muted pr-1 -rotate-[0.8deg]">
              (safe to test anything!)
            </span>
          </div>
        </div>

        {/* Main Sketchbook Sign-In Sheet */}
        <section className="sketch-box p-5 sm:p-7 space-y-6">
          {error && (
            <div className="bg-[#FECDD3]/75 border-2 border-danger text-danger px-4 py-2.5 sketch-btn-radius text-[15px] font-semibold">
              {error}
            </div>
          )}

          <form className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center" onSubmit={handleSubmit}>
            <div className="flex-1">
              <label htmlFor="account-identifier" className="sr-only">
                Account ID or Email
              </label>
              <Input
                id="account-identifier"
                type="text"
                placeholder="Type an account ID (e.g. acc_pro_202) or email..."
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
              <span>{authLoading ? "Opening..." : "Open Account"}</span>
              <ArrowRight className="w-4 h-4" />
            </Button>
          </form>

          <div className="pt-2 border-t-2 border-dashed border-ink/20">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
              <div className="flex items-center gap-2">
                <TapeTag wash="blue" tilt={-0.6}>
                  {accountsLoading ? "Loading test accounts..." : "1-Click Test Accounts"}
                </TapeTag>
                <SketchArrow direction="right" className="hidden sm:block w-10 h-5" />
                <MarginNote tilt={-1} className="hidden sm:inline-flex">
                  pick one to jump in!
                </MarginNote>
              </div>
              <span className="font-mono text-[12px] text-muted tabular-nums">
                {accounts.length} {accounts.length === 1 ? "account" : "accounts"} ready
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              {accounts.map((acc, index) => (
                <button
                  key={acc.account_id}
                  type="button"
                  disabled={authLoading}
                  onClick={() => onLogin(acc.account_id)}
                  className={`group text-left bg-paper border-2 border-ink sketch-btn-radius sketch-shadow-sm p-4 flex flex-col gap-2.5 transition-all duration-150 hover:-translate-y-0.5 hover:rotate-0 disabled:opacity-55 disabled:cursor-wait ${CARD_TILTS[index % CARD_TILTS.length]} ${CARD_WASHES[index % CARD_WASHES.length]}`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] font-medium text-muted uppercase tracking-wider tabular-nums">
                      #{index + 1}
                    </span>
                    <Badge variant={getTierBadgeVariant(acc.tier)} stamp>
                      {acc.tier}
                    </Badge>
                  </div>

                  <div className="min-w-0">
                    <div className="font-display font-bold text-[22px] text-ink leading-tight">
                      {acc.name}
                    </div>
                    <div className="font-mono text-[12px] text-muted mt-1 break-all">
                      {acc.account_id}
                    </div>
                    <div className="text-[14px] text-muted truncate mt-0.5">
                      {acc.email}
                    </div>
                  </div>

                  <div className="mt-auto pt-2.5 border-t-2 border-dashed border-ink/20 flex items-center justify-between text-[12.5px] font-mono text-ink tabular-nums">
                    <span className="font-semibold">${Number(acc.balance_usd).toFixed(2)}</span>
                    <span className="inline-flex items-center gap-1 text-muted">
                      <KeyRound className="w-3.5 h-3.5" />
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
