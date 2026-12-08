import React from "react";
import { cn } from "../lib/utils.js";

/**
 * Yellow highlighter tape strip (#EDBD2E) with subtle rotation and soft paper shadow.
 */
export function TapeTag({
  children,
  className,
  tilt = -0.8,
  as: Component = "span",
  ...props
}) {
  return (
    <Component
      style={{ transform: `rotate(${tilt}deg)` }}
      className={cn(
        "inline-flex items-center gap-1.5 px-2.5 py-0.5 bg-tape text-ink font-stamp text-[11px] uppercase tracking-[0.08em] leading-tight whitespace-nowrap rounded-[2px] paper-shadow-sm select-none",
        className
      )}
      {...props}
    >
      {children}
    </Component>
  );
}

const TILE_THEMES = [
  "bg-ink text-paper",
  "bg-tape text-ink",
  "bg-sheet text-ink border border-ink/15",
];

const TILE_TILTS = [-2.4, 1.8, -1.4, 2.0, -2.0, 1.5, -1.7];

/**
 * Cut-out ransom-note letter/token tiles for 1–2 hero focal spots.
 */
export function RansomWord({ text, className, size = "md" }) {
  const tokens = String(text)
    .trim()
    .split(/\s+/)
    .filter(Boolean);

  const sizeClass =
    size === "lg"
      ? "px-2.5 py-1 text-[20px] sm:text-[24px] min-w-[30px]"
      : "px-2 py-0.5 text-[15px] sm:text-[17px] min-w-[24px]";

  return (
    <span
      className={cn("inline-flex flex-wrap items-center gap-1.5 select-none", className)}
      aria-label={tokens.join("")}
    >
      {tokens.map((char, idx) => {
        const theme = TILE_THEMES[idx % TILE_THEMES.length];
        const tilt = TILE_TILTS[idx % TILE_TILTS.length];
        return (
          <span
            key={`${char}-${idx}`}
            style={{ transform: `rotate(${tilt}deg)` }}
            className={cn(
              "inline-flex items-center justify-center font-display font-bold leading-none rounded-[2px] paper-shadow-sm",
              sizeClass,
              theme
            )}
          >
            {char}
          </span>
        );
      })}
    </span>
  );
}

/**
 * Torn-paper FIG. title card with deckled clip-path edge and diffused drop shadow.
 */
export function TornTitleCard({ fig, title, subtitle, children, className }) {
  return (
    <div className={cn("torn-card-wrap", className)}>
      <div className="torn-card bg-sheet px-6 py-5 sm:px-7 sm:py-6">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          {fig && <TapeTag>{fig}</TapeTag>}
          {subtitle && (
            <span className="font-mono text-[11px] uppercase tracking-[0.08em] text-muted">
              {subtitle}
            </span>
          )}
        </div>
        {title && (
          <h1 className="font-display text-2xl sm:text-[32px] font-bold text-ink tracking-[-0.02em] leading-[1.12] m-0">
            {title}
          </h1>
        )}
        {children}
      </div>
    </div>
  );
}
