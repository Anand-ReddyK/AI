import React from "react";
import { Input as BaseInput } from "@base-ui/react/input";
import { cn } from "../../lib/utils.js";

export function Input({ className, ...props }) {
  return (
    <BaseInput
      className={cn(
        "w-full bg-paper text-ink placeholder:text-muted/70 border border-ink/70 rounded-[4px] px-3.5 py-2 text-sm outline-none transition-colors focus:border-ink focus:ring-2 focus:ring-tape/60 disabled:opacity-55 disabled:cursor-not-allowed",
        className
      )}
      {...props}
    />
  );
}
