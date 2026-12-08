import React, { useEffect, useState } from "react";
import { Palette } from "lucide-react";
import { cn } from "../lib/utils.js";

export const PALETTES = [
  {
    id: "terracotta",
    label: "Terracotta",
    swatch: "#C2410C",
    paper: "#FAFAF5",
  },
  {
    id: "cobalt",
    label: "Cobalt",
    swatch: "#1D4ED8",
    paper: "#F6F8FC",
  },
  {
    id: "forest",
    label: "Forest",
    swatch: "#15803D",
    paper: "#F7F9F4",
  },
  {
    id: "plum",
    label: "Plum & Ochre",
    swatch: "#86198F",
    paper: "#FBF8F6",
  },
];

const STORAGE_KEY = "supportops_sketch_palette";

export function usePalette() {
  const [palette, setPalette] = useState(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved && PALETTES.some((p) => p.id === saved)) {
        return saved;
      }
    } catch {
      // ignore storage errors
    }
    return "terracotta";
  });

  useEffect(() => {
    document.documentElement.dataset.palette = palette;
    try {
      localStorage.setItem(STORAGE_KEY, palette);
    } catch {
      // ignore storage errors
    }
  }, [palette]);

  return [palette, setPalette];
}

export default function PaletteSwitcher({ palette, onChange, className }) {
  return (
    <div
      className={cn(
        "inline-flex flex-wrap items-center gap-1.5 px-2.5 py-1.5 bg-paper border-2 border-ink sketch-btn-radius sketch-shadow-sm",
        className
      )}
      role="group"
      aria-label="Color palette switcher"
    >
      <span className="inline-flex items-center gap-1 font-display font-bold text-[15px] text-muted pr-1">
        <Palette className="w-3.5 h-3.5 text-accent" />
        Colors:
      </span>
      {PALETTES.map((p) => {
        const active = p.id === palette;
        return (
          <button
            key={p.id}
            type="button"
            onClick={() => onChange(p.id)}
            aria-pressed={active}
            className={cn(
              "inline-flex items-center gap-1.5 px-2.5 py-0.5 text-[13.5px] font-semibold sketch-pill-radius border-[1.5px] transition-all cursor-pointer",
              active
                ? "bg-ink text-paper border-ink -rotate-[0.6deg]"
                : "bg-sheet text-ink border-ink/35 hover:border-ink hover:-rotate-[0.4deg]"
            )}
          >
            <span
              className="w-3 h-3 rounded-full border border-ink/70 shrink-0"
              style={{ backgroundColor: p.swatch }}
              aria-hidden="true"
            />
            <span>{p.label}</span>
          </button>
        );
      })}
    </div>
  );
}
