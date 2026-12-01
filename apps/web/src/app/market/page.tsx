import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function MarketIntelligencePage() {
  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
          Market Intelligence
        </h1>
        <Badge variant="neutral">Scheduled — Phase 2</Badge>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>DhanHQ v2 Read-Only Market Feed</CardTitle>
          <CardDescription>
            No fabricated quotes or simulated ticks are rendered prior to Phase 2 integration.
          </CardDescription>
        </CardHeader>
        <CardContent className="text-sm text-slate-400">
          Planned scope: NIFTY, BANKNIFTY, and INDIAVIX live feed status, explicit exchange vs.
          receive timestamps, freshness badges, and immutable Parquet raw archival.
        </CardContent>
      </Card>
    </div>
  );
}
