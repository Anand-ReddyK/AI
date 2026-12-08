import React from "react";
import { Button as BaseButton } from "@base-ui/react/button";
import { cn } from "../../lib/utils.js";

const VARIANT_CLASSES = {
  primary:
    "bg-tape text-ink border border-ink paper-shadow-sm hover:bg-tape-hover active:translate-x-[1px] active:translate-y-[1px] active:shadow-none",
  secondary:
    "bg-paper text-ink border border-ink/80 hover:bg-background active:translate-x-[0.5px] active:translate-y-[0.5px]",
  ghost:
    "bg-transparent text-ink border border-transparent hover:bg-ink/5 hover:border-ink/20",
  danger:
    "bg-[#FEE2E2] text-danger border border-danger hover:bg-[#FECACA]",
  ink:
    "bg-ink text-paper border border-ink hover:bg-ink/90",
};

const SIZE_CLASSES = {
  sm: "px-2.5 py-1 text-xs rounded-[4px]",
  md: "px-3.5 py-2 text-[13.5px] rounded-[4px]",
  lg: "px-4 py-2.5 text-sm rounded-[4px]",
  icon: "p-2 rounded-[4px]",
};

export function Button({
  className,
  variant = "primary",
  size = "md",
  type = "button",
  ...props
}) {
  return (
    <BaseButton
      type={type}
      className={cn(
        "inline-flex items-center justify-center gap-1.5 font-semibold tracking-tight transition-all duration-100 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed disabled:shadow-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink",
        VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary,
        SIZE_CLASSES[size] || SIZE_CLASSES.md,
        className
      )}
      {...props}
    />
  );
}
