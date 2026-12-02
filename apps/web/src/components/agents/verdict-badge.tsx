import type { AssessmentVerdict } from "@quant-ai/api-contracts";
import { Badge } from "@/components/ui/badge";

const VERDICT_STYLES: Record<
  AssessmentVerdict,
  { label: string; variant: "success" | "danger" | "warning" | "neutral" | "default" }
> = {
  bullish: { label: "Bullish", variant: "success" },
  bearish: { label: "Bearish", variant: "danger" },
  neutral: { label: "Neutral", variant: "default" },
  no_signal: { label: "No Signal", variant: "neutral" },
  insufficient_data: { label: "Insufficient Data", variant: "warning" },
};

export function VerdictBadge({ verdict }: { verdict: AssessmentVerdict }) {
  const meta = VERDICT_STYLES[verdict] ?? { label: verdict, variant: "neutral" as const };
  return <Badge variant={meta.variant}>{meta.label}</Badge>;
}
