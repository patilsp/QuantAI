import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-xs font-medium leading-4",
  {
    variants: {
      variant: {
        default: "bg-accent/10 text-accent-text",
        success: "bg-pos/10 text-pos",
        warning: "bg-warn/10 text-warn",
        danger: "bg-neg/10 text-neg",
        neutral: "bg-selected/70 text-ink-2",
      },
    },
    defaultVariants: { variant: "neutral" },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
