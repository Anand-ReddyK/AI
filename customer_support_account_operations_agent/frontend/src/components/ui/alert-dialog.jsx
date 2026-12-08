import React from "react";
import { AlertDialog as BaseAlertDialog } from "@base-ui/react/alert-dialog";
import { cn } from "../../lib/utils.js";

export function AlertDialog(props) {
  return <BaseAlertDialog.Root {...props} />;
}

export function AlertDialogTrigger(props) {
  return <BaseAlertDialog.Trigger {...props} />;
}

export function AlertDialogPortal(props) {
  return <BaseAlertDialog.Portal {...props} />;
}

export function AlertDialogBackdrop({ className, ...props }) {
  return (
    <BaseAlertDialog.Backdrop
      className={cn(
        "fixed inset-0 z-50 bg-[#1d1c20]/40 backdrop-blur-[2px] transition-opacity duration-150 ease-out data-[starting-style]:opacity-0 data-[ending-style]:opacity-0",
        className
      )}
      {...props}
    />
  );
}

export function AlertDialogViewport({ className, ...props }) {
  return (
    <BaseAlertDialog.Viewport
      className={cn(
        "fixed inset-0 z-50 flex items-center justify-center p-4 overflow-y-auto",
        className
      )}
      {...props}
    />
  );
}

export function AlertDialogContent({ className, children, ...props }) {
  return (
    <AlertDialogPortal>
      <AlertDialogBackdrop />
      <AlertDialogViewport>
        <BaseAlertDialog.Popup
          className={cn(
            "relative w-full max-w-md bg-[#FAF8F3] text-[#1D1C20] border-2 border-[#1D1C20] sketch-btn-radius",
            "shadow-[0_20px_48px_-14px_rgba(29,28,32,0.34),3px_4px_0px_rgba(29,28,32,0.18)]",
            "transition-all duration-150 ease-out data-[starting-style]:opacity-0 data-[starting-style]:scale-95 data-[ending-style]:opacity-0 data-[ending-style]:scale-95",
            "focus-visible:outline-2 focus-visible:outline-dashed focus-visible:outline-offset-2 focus-visible:outline-accent",
            className
          )}
          {...props}
        >
          {children}
        </BaseAlertDialog.Popup>
      </AlertDialogViewport>
    </AlertDialogPortal>
  );
}

export function AlertDialogHeader({ className, ...props }) {
  return (
    <div
      className={cn(
        "px-5 pt-4 pb-3 bg-[#F1EDE4] border-b-2 border-dashed border-[#1D1C20]/20 rounded-t-[inherit]",
        className
      )}
      {...props}
    />
  );
}

export function AlertDialogTitle({ className, ...props }) {
  return (
    <BaseAlertDialog.Title
      className={cn(
        "font-display font-bold text-[24px] text-[#1D1C20] leading-tight m-0",
        className
      )}
      {...props}
    />
  );
}

export function AlertDialogDescription({ className, ...props }) {
  return (
    <BaseAlertDialog.Description
      className={cn(
        "px-5 py-4 text-[15.5px] text-[#1D1C20]/85 leading-relaxed m-0",
        className
      )}
      {...props}
    />
  );
}

export function AlertDialogFooter({ className, ...props }) {
  return (
    <div
      className={cn(
        "px-5 py-3.5 bg-[#F1EDE4]/65 border-t-2 border-dashed border-[#1D1C20]/15 flex items-center justify-end gap-2.5 rounded-b-[inherit]",
        className
      )}
      {...props}
    />
  );
}

export function AlertDialogClose({ className, ...props }) {
  return (
    <BaseAlertDialog.Close
      className={cn(
        "inline-flex items-center justify-center gap-1.5 font-semibold sketch-btn-radius transition-all duration-150 cursor-pointer",
        className
      )}
      {...props}
    />
  );
}
