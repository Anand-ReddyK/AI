import React from "react";
import { cn } from "../../lib/utils.js";

export function Card({ className, shadow = true, ...props }) {
  return (
    <div
      className={cn(
        "bg-sheet border border-ink/16 rounded-[6px] text-ink",
        shadow && "paper-shadow",
        className
      )}
      {...props}
    />
  );
}

export function CardHeader({ className, ...props }) {
  return (
    <div
      className={cn("px-5 py-4 border-b border-ink/15", className)}
      {...props}
    />
  );
}

export function CardTitle({ className, ...props }) {
  return (
    <h3
      className={cn("font-display font-bold text-ink leading-snug", className)}
      {...props}
    />
  );
}

export function CardContent({ className, ...props }) {
  return <div className={cn("px-5 py-4", className)} {...props} />;
}
