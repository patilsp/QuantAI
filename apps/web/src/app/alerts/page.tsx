import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function SmartAlertsPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
          Smart Alerts
        </h1>
        <Badge variant="neutral">Scheduled — Phase 3</Badge>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Deterministic Alert Engine</CardTitle>
          <CardDescription>
            Alerts suppress automatically when market data freshness degrades.
          </CardDescription>
        </CardHeader>
        <CardContent className="text-sm text-slate-400">
          Planned scope: configurable price, volatility, OI surge, and feed-health alerts with
          idempotent cooldowns and delivery audit trails.
        </CardContent>
      </Card>
    </div>
  );
}
