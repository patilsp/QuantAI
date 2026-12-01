import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function OptionsAnalyticsPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
          Options Analytics
        </h1>
        <Badge variant="neutral">Scheduled — Phase 4</Badge>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>NIFTY &amp; BANKNIFTY Option Chain Analytics</CardTitle>
          <CardDescription>
            Deterministic NumPy/Polars/SciPy calculations — missing values preserved as null.
          </CardDescription>
        </CardHeader>
        <CardContent className="text-sm text-slate-400">
          Planned scope: Black-Scholes IV and Greeks, OI/volume build-up, PCR, ATM straddle
          pricing, and bid-ask liquidity screening for intraday CE/PE buying.
        </CardContent>
      </Card>
    </div>
  );
}
