import React from "react";
import { Button as BaseButton } from "@base-ui/react/button";
import { cn } from "../../lib/utils.js";

const VARIANT_CLASSES = {
  primary:
    "bg-accent text-[#FAFAF5] border-2 border-ink sketch-shadow-sm hover:bg-accent-hover hover:rotate-[0.8deg] hover:scale-[1.02] active:translate-y-[1px]",
  secondary:
    "bg-paper text-ink border-2 border-ink sketch-shadow-sm hover:bg-[#FEF08A]/45 hover:-rotate-[0.6deg] hover:scale-[1.01] active:translate-y-[1px]",
  ghost:
    "bg-transparent text-ink border-2 border-transparent hover:bg-[#FEF08A]/35 hover:border-ink/40",
  danger:
    "bg-[#FEE2E2] text-danger border-2 border-danger sketch-shadow-sm hover:bg-[#FECACA] hover:rotate-[0.6deg]",
  ink:
    "bg-ink text-[#FAFAF5] border-2 border-ink sketch-shadow-sm hover:bg-muted hover:rotate-[0.6deg]",
};

const SIZE_CLASSES = {
  sm: "px-3 py-1 text-[14px]",
  md: "px-4 py-2 text-[15.5px]",
  lg: "px-5 py-2.5 text-[16.5px]",
  icon: "p-2",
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
        "inline-flex items-center justify-center gap-1.5 font-semibold sketch-btn-radius transition-all duration-150 cursor-pointer disabled:opacity-75 disabled:bg-[#E7E5E4] disabled:text-muted disabled:border-ink/50 disabled:cursor-not-allowed disabled:shadow-none disabled:transform-none focus-visible:outline-2 focus-visible:outline-dashed focus-visible:outline-offset-2 focus-visible:outline-accent",
        VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary,
        SIZE_CLASSES[size] || SIZE_CLASSES.md,
        className
      )}
      {...props}
    />
  );
}
