import React from "react";
import { cn } from "../lib/utils.js";

/**
 * Highlighter-wash tag with hand-drawn dashed outline and slight tilt.
 */
export function TapeTag({
  children,
  className,
  tilt = -0.8,
  wash = "yellow",
  as: Component = "span",
  ...props
}) {
  const washMap = {
    yellow: "bg-[#FEF08A]/70",
    blue: "bg-[#BFDBFE]/65",
    green: "bg-[#BBF7D0]/65",
    accent: "bg-accent text-[#FAFAF5]",
  };

  return (
    <Component
      style={{ transform: `rotate(${tilt}deg)` }}
      className={cn(
        "inline-flex items-center gap-1.5 px-2.5 py-0.5 text-ink font-display font-bold text-[15px] leading-tight whitespace-nowrap border-[1.5px] border-ink sketch-btn-radius sketch-shadow-sm select-none",
        washMap[wash] || washMap.yellow,
        className
      )}
      {...props}
    >
      {children}
    </Component>
  );
}

/**
 * Handwritten margin annotation (e.g., "<- try one of these!").
 */
export function MarginNote({ children, className, tilt = -1.5 }) {
  return (
    <span
      style={{ transform: `rotate(${tilt}deg)` }}
      className={cn(
        "inline-flex items-center gap-1 font-display font-semibold text-[17px] text-accent leading-none select-none",
        className
      )}
    >
      {children}
    </span>
  );
}

/**
 * Hand-drawn curved arrow SVG that draws in on load.
 */
export function SketchArrow({ className, direction = "down-right" }) {
  if (direction === "right") {
    return (
      <svg
        viewBox="0 0 64 28"
        fill="none"
        className={cn("w-12 h-6 text-accent shrink-0", className)}
        aria-hidden="true"
      >
        <path
          d="M 4 16 C 20 11, 38 12, 56 15"
          stroke="currentColor"
          strokeWidth="2.4"
          strokeLinecap="round"
          className="sketch-draw-path"
        />
        <path
          d="M 46 8 C 51 11, 55 14, 58 15 C 54 18, 50 21, 45 24"
          stroke="currentColor"
          strokeWidth="2.4"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    );
  }

  return (
    <svg
      viewBox="0 0 56 44"
      fill="none"
      className={cn("w-11 h-9 text-accent shrink-0", className)}
      aria-hidden="true"
    >
      <path
        d="M 6 6 C 18 8, 32 18, 42 35 M 31 32 C 36 34, 41 36, 44 37 C 44 32, 45 27, 47 22"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="sketch-draw-path"
      />
    </svg>
  );
}

/**
 * Hand-drawn wavy highlighter underline for key headings.
 */
export function SketchUnderline({ className }) {
  return (
    <svg
      viewBox="0 0 220 14"
      fill="none"
      preserveAspectRatio="none"
      className={cn("w-full h-3 text-accent/85", className)}
      aria-hidden="true"
    >
      <path
        d="M 3 9 C 45 3, 95 12, 145 5 C 175 2, 198 8, 217 6"
        stroke="currentColor"
        strokeWidth="3"
        strokeLinecap="round"
        className="sketch-draw-path"
      />
    </svg>
  );
}

/**
 * Sketchbook paper card with wobbly border, slight rotation, and pencil offset shadow.
 */
export function TornTitleCard({ fig, title, subtitle, children, className, tilt = -0.4 }) {
  return (
    <div
      style={{ transform: `rotate(${tilt}deg)` }}
      className={cn(
        "sketch-box-alt px-6 py-5 sm:px-7 sm:py-6 transition-transform duration-200",
        className
      )}
    >
      {(fig || subtitle) && (
        <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
          {fig && <TapeTag tilt={-1}>{fig}</TapeTag>}
          {subtitle && (
            <span className="font-display font-semibold text-[16px] text-muted">
              {subtitle}
            </span>
          )}
        </div>
      )}
      {title && (
        <h1 className="font-display text-3xl sm:text-[36px] font-bold text-ink leading-[1.08] m-0">
          {title}
        </h1>
      )}
      {children}
    </div>
  );
}

/**
 * Legacy export kept for compatibility; renders as a warm sketch highlight pill.
 */
export function RansomWord({ text, className }) {
  const clean = String(text).replace(/\s+/g, "");
  return (
    <span
      className={cn(
        "inline-flex items-center px-3 py-1 bg-[#FEF08A]/70 border-2 border-ink sketch-pill-radius font-display font-bold text-[19px] text-ink sketch-shadow-sm -rotate-1 select-none",
        className
      )}
    >
      {clean}
    </span>
  );
}
