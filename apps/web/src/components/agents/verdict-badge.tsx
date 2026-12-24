import type { AssessmentVerdict } from "@quant-ai/api-contracts";
import { AlertTriangle, CircleSlash, Minus, TrendingDown, TrendingUp } from "lucide-react";
import { Badge } from "@/components/ui/badge";

const VERDICT_STYLES: Record<
  AssessmentVerdict,
  {
    label: string;
    variant: "success" | "danger" | "warning" | "neutral" | "default";
    icon: typeof TrendingUp;
  }
> = {
  bullish: { label: "Bullish", variant: "success", icon: TrendingUp },
  bearish: { label: "Bearish", variant: "danger", icon: TrendingDown },
  neutral: { label: "Neutral", variant: "default", icon: Minus },
  no_signal: { label: "No Signal", variant: "neutral", icon: CircleSlash },
  insufficient_data: { label: "Insufficient Data", variant: "warning", icon: AlertTriangle },
};

export function VerdictBadge({ verdict }: { verdict: AssessmentVerdict }) {
  const meta = VERDICT_STYLES[verdict] ?? {
    label: verdict,
    variant: "neutral" as const,
    icon: CircleSlash,
  };
  const Icon = meta.icon;
  return (
    <Badge variant={meta.variant}>
      <Icon aria-hidden="true" className="h-3 w-3 shrink-0" />
      <span>{meta.label}</span>
    </Badge>
  );
}
