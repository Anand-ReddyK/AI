import React from "react";
import { Input as BaseInput } from "@base-ui/react/input";
import { cn } from "../../lib/utils.js";

export function Input({ className, ...props }) {
  return (
    <BaseInput
      className={cn(
        "w-full bg-paper text-ink placeholder:text-muted/75 border-2 border-ink sketch-btn-radius px-3.5 py-2 text-[15.5px] outline-none transition-all focus:bg-[#FFF9F0] focus:ring-2 focus:ring-accent/35 disabled:opacity-55 disabled:cursor-not-allowed",
        className
      )}
      {...props}
    />
  );
}
