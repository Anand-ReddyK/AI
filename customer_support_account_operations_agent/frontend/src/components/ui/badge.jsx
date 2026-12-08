import React from "react";
import { cn } from "../../lib/utils.js";

const BADGE_VARIANTS = {
  tape: "bg-tape text-ink border-ink",
  ink: "bg-ink text-paper border-ink",
  paper: "bg-paper text-ink border-ink/40",
  safe: "bg-[#DCFCE7] text-safe border-safe/50",
  danger: "bg-[#FEE2E2] text-danger border-danger/60",
  warn: "bg-[#FEF3C7] text-warn border-warn/50",
  muted: "bg-ink/5 text-muted border-ink/20",
};

export function Badge({
  className,
  variant = "paper",
  stamp = false,
  ...props
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-[0.06em] border rounded-[3px] leading-tight whitespace-nowrap",
        stamp && "font-stamp tracking-[0.08em]",
        BADGE_VARIANTS[variant] || BADGE_VARIANTS.paper,
        className
      )}
      {...props}
    />
  );
}
