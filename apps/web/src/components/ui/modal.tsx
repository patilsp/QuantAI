"use client";

import { useEffect, useRef, type ReactNode } from "react";
import { cn } from "@/lib/utils";

type ModalSide = "center" | "left" | "right";

const SIDE_CLASS: Record<ModalSide, string> = {
  center:
    "mx-auto mt-[10vh] mb-auto w-[min(36rem,calc(100vw-2rem))] max-h-[70vh] rounded-lg border border-line shadow-lg",
  left: "m-0 mr-auto h-dvh max-h-none w-72 max-w-[85vw] rounded-none border-r border-line",
  right: "m-0 ml-auto h-dvh max-h-none w-[min(26rem,100vw)] rounded-none border-l border-line",
};

/**
 * Accessible modal on the native <dialog> element: built-in focus trap, Escape to dismiss,
 * inert background, and automatic focus restoration to the opener.
 */
export function Modal({
  open,
  onClose,
  label,
  side = "center",
  className,
  children,
}: {
  open: boolean;
  onClose: () => void;
  label: string;
  side?: ModalSide;
  className?: string;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      aria-label={label}
      onClose={onClose}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
      className={cn("bg-canvas p-0 text-ink backdrop:bg-black/40", SIDE_CLASS[side], className)}
    >
      {open ? children : null}
    </dialog>
  );
}
