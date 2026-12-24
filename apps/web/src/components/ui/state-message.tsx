import * as React from "react";
import { AlertTriangle, CircleSlash, Info, Lock, WifiOff } from "lucide-react";
import { cn } from "@/lib/utils";

type StateTone = "empty" | "error" | "unavailable" | "stale" | "signin";

const STATE_ICON = {
  empty: CircleSlash,
  error: AlertTriangle,
  unavailable: WifiOff,
  stale: AlertTriangle,
  signin: Lock,
} as const;

/**
 * One component for every non-happy data state so wording and layout stay consistent:
 * empty (legitimately no rows), unavailable (feed/data missing), stale, error, signin.
 */
export function StateMessage({
  tone,
  title,
  description,
  action,
  className,
}: {
  tone: StateTone;
  title: string;
  description?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}) {
  const Icon = STATE_ICON[tone];
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cn("flex items-start gap-3 rounded-md border border-dashed border-line-strong px-4 py-4", className)}
    >
      <Icon
        aria-hidden="true"
        className={cn(
          "mt-0.5 h-4 w-4 shrink-0",
          tone === "error" ? "text-neg" : tone === "stale" ? "text-warn" : "text-ink-muted",
        )}
      />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium text-ink">{title}</p>
        {description ? <p className="mt-0.5 text-xs text-ink-2">{description}</p> : null}
        {action ? <div className="mt-2">{action}</div> : null}
      </div>
    </div>
  );
}

export function Callout({
  tone = "info",
  children,
  className,
}: {
  tone?: "info" | "warning" | "danger";
  children: React.ReactNode;
  className?: string;
}) {
  const palette = {
    info: "bg-accent/8 text-ink-2",
    warning: "bg-warn/10 text-ink",
    danger: "bg-neg/10 text-ink",
  } as const;
  const iconTone = { info: "text-accent-text", warning: "text-warn", danger: "text-neg" } as const;
  return (
    <div className={cn("flex items-start gap-2 rounded-md px-3 py-2 text-xs", palette[tone], className)}>
      {tone === "info" ? (
        <Info aria-hidden="true" className={cn("mt-0.5 h-3.5 w-3.5 shrink-0", iconTone[tone])} />
      ) : (
        <AlertTriangle aria-hidden="true" className={cn("mt-0.5 h-3.5 w-3.5 shrink-0", iconTone[tone])} />
      )}
      <div className="min-w-0">{children}</div>
    </div>
  );
}
