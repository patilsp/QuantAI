import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function NewsIntelligencePage() {
  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
          News Intelligence
        </h1>
        <Badge variant="neutral">Scheduled — Phase 3</Badge>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Financial &amp; Macro News Feed</CardTitle>
          <CardDescription>
            No placeholder headlines are generated in Phase 0.
          </CardDescription>
        </CardHeader>
        <CardContent className="text-sm text-slate-400">
          Planned scope: deduplicated NSE/BSE/RBI/SEBI updates and macro catalysts tagged for
          NIFTY and BANKNIFTY relevance with full source provenance.
        </CardContent>
      </Card>
    </div>
  );
}
