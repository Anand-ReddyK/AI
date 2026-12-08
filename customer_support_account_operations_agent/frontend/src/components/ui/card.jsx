import React from "react";
import { cn } from "../../lib/utils.js";

export function Card({ className, shadow = true, ...props }) {
  return (
    <div
      className={cn(
        "bg-sheet border-2 border-ink sketch-btn-radius text-ink",
        shadow && "sketch-shadow-sm",
        className
      )}
      {...props}
    />
  );
}

export function CardHeader({ className, ...props }) {
  return (
    <div
      className={cn("px-5 py-4 border-b-2 border-dashed border-ink/25", className)}
      {...props}
    />
  );
}

export function CardTitle({ className, ...props }) {
  return (
    <h3
      className={cn("font-display font-bold text-xl text-ink leading-snug", className)}
      {...props}
    />
  );
}

export function CardContent({ className, ...props }) {
  return <div className={cn("px-5 py-4", className)} {...props} />;
}
