import React from "react";
import { Collapsible as BaseCollapsible } from "@base-ui/react/collapsible";
import { cn } from "../../lib/utils.js";

export function Collapsible({ className, ...props }) {
  return <BaseCollapsible.Root className={cn("w-full", className)} {...props} />;
}

export function CollapsibleTrigger({ className, ...props }) {
  return (
    <BaseCollapsible.Trigger
      className={cn(
        "cursor-pointer select-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink",
        className
      )}
      {...props}
    />
  );
}

export function CollapsiblePanel({ className, ...props }) {
  return (
    <BaseCollapsible.Panel
      className={cn(
        "overflow-hidden transition-[height,opacity] duration-150 ease-out data-[starting-style]:opacity-0 data-[ending-style]:opacity-0",
        className
      )}
      {...props}
    />
  );
}
