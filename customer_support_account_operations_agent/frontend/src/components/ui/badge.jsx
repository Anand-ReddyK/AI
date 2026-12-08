import React from "react";
import { cn } from "../../lib/utils.js";

const BADGE_VARIANTS = {
  tape: "bg-[#FEF08A]/75 text-ink border-ink",
  ink: "bg-ink text-[#FAFAF5] border-ink",
  paper: "bg-paper text-ink border-ink/70",
  safe: "bg-[#BBF7D0]/75 text-safe border-safe",
  danger: "bg-[#FECDD3]/80 text-danger border-danger",
  warn: "bg-[#FDE68A]/80 text-warn border-warn",
  muted: "bg-ink/8 text-muted border-ink/35",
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
        "inline-flex items-center gap-1 px-2.5 py-0.5 text-[12.5px] font-semibold border-[1.5px] sketch-pill-radius leading-tight whitespace-nowrap",
        stamp && "font-display text-[14px] font-bold tracking-[0.02em]",
        BADGE_VARIANTS[variant] || BADGE_VARIANTS.paper,
        className
      )}
      {...props}
    />
  );
}
