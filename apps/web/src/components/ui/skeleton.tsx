import * as React from "react";
import { cn } from "@/lib/utils";

/** Stable placeholder for initial loading only. Never use for unavailable financial values. */
export function Skeleton({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      aria-hidden="true"
      className={cn("animate-pulse rounded bg-selected/70", className)}
      {...props}
    />
  );
}
