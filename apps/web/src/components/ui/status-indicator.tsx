import { cn } from "@/lib/utils";

export type StatusTone = "pos" | "warn" | "neg" | "info" | "neutral";

const DOT: Record<StatusTone, string> = {
  pos: "bg-pos",
  warn: "bg-warn",
  neg: "bg-neg",
  info: "bg-accent",
  neutral: "bg-ink-muted",
};

/** Dot + text label. The label is mandatory so state is never communicated by colour alone. */
export function StatusIndicator({
  tone,
  label,
  className,
}: {
  tone: StatusTone;
  label: string;
  className?: string;
}) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 text-xs text-ink-2", className)}>
      <span aria-hidden="true" className={cn("h-1.5 w-1.5 rounded-full", DOT[tone])} />
      {label}
    </span>
  );
}
