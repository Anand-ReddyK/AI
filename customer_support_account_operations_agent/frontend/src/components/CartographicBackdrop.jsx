import React from "react";

/**
 * Warm sketchbook paper backdrop with subtle dot-grid ruling and soft watercolor washes.
 * Uses CSS variables so the backdrop updates in real time when switching palettes.
 */
export default function CartographicBackdrop({ variant = "hero" }) {
  const isHero = variant === "hero";
  const washOpacity = isHero ? 0.52 : 0.34;

  return (
    <div
      className="fixed inset-0 w-full h-full pointer-events-none select-none overflow-hidden z-0 bg-background transition-colors duration-200"
      aria-hidden="true"
    >
      <svg
        viewBox="0 0 1600 960"
        preserveAspectRatio="xMidYMid slice"
        className="w-full h-full block"
      >
        <defs>
          {/* Subtle notebook dot-grid */}
          <pattern
            id="sketch-dot-grid"
            width="28"
            height="28"
            patternUnits="userSpaceOnUse"
          >
            <circle cx="14" cy="14" r="1.05" fill="rgba(28, 25, 23, 0.12)" />
          </pattern>
        </defs>

        {/* Off-white paper base */}
        <rect x="0" y="0" width="1600" height="960" style={{ fill: "var(--color-background)" }} />

        {/* Soft watercolor washes in corners */}
        <g opacity={washOpacity}>
          <path
            d="M -60 -40 C 160 -20, 340 60, 290 210 C 240 340, 60 310, -60 260 Z"
            style={{ fill: "var(--sk-wash-1)" }}
          />
          <path
            d="M 1320 -50 C 1490 -20, 1650 80, 1640 270 C 1510 310, 1340 240, 1280 120 C 1240 40, 1270 -30, 1320 -50 Z"
            style={{ fill: "var(--sk-wash-2)" }}
          />
          <path
            d="M 1180 780 C 1340 710, 1540 740, 1640 860 L 1640 1000 L 1140 1000 C 1100 910, 1110 820, 1180 780 Z"
            style={{ fill: "var(--sk-wash-3)" }}
          />
          {isHero && (
            <path
              d="M -40 740 C 90 690, 240 740, 270 860 C 290 940, 160 990, -40 990 Z"
              style={{ fill: "var(--sk-wash-4)" }}
            />
          )}
        </g>

        {/* Dot-grid notebook texture */}
        <rect x="0" y="0" width="1600" height="960" fill="url(#sketch-dot-grid)" />

        {/* Faint notebook margin line on hero */}
        {isHero && (
          <line
            x1="84"
            y1="0"
            x2="84"
            y2="960"
            style={{ stroke: "var(--sk-margin-line)" }}
            strokeWidth="1.5"
            strokeDasharray="8 6"
          />
        )}
      </svg>
    </div>
  );
}
