"use client";

import type { AgentName } from "@quant-ai/api-contracts";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, CheckCircle2, Play, ShieldAlert, XCircle } from "lucide-react";
import { useState } from "react";
import { VerdictBadge } from "@/components/agents/verdict-badge";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { quantApiClient } from "@/lib/api-client";

const AGENT_OPTIONS: { value: AgentName; label: string }[] = [
  { value: "chief_market_analyst", label: "Chief Market Analyst" },
  { value: "technical_analyst_agent", label: "Technical Analyst Agent" },
  { value: "news_intelligence_agent", label: "News Intelligence Agent" },
  { value: "options_analyst_agent", label: "Options Analyst Agent" },
  { value: "strategy_research_agent", label: "Strategy Research Agent" },
  { value: "engineering_maintenance_agent", label: "Engineering Maintenance Agent" },
];

export default function AgentsPage() {
  const queryClient = useQueryClient();
  const [selectedAgent, setSelectedAgent] = useState<AgentName>("chief_market_analyst");
  const [selectedInstrument, setSelectedInstrument] = useState<"NIFTY" | "BANKNIFTY">("NIFTY");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const runsQuery = useQuery({
    queryKey: ["agent-runs"],
    queryFn: quantApiClient.listAgentRuns,
    refetchInterval: 20_000,
    retry: false,
  });

  const assessmentsQuery = useQuery({
    queryKey: ["agent-assessments"],
    queryFn: () => quantApiClient.listAgentAssessments(),
    refetchInterval: 20_000,
    retry: false,
  });

  const approvalsQuery = useQuery({
    queryKey: ["agent-approvals"],
    queryFn: () => quantApiClient.listAgentApprovals(),
    refetchInterval: 20_000,
    retry: false,
  });

  const runMutation = useMutation({
    mutationFn: () =>
      quantApiClient.runAgentBriefing({
        agent_name: selectedAgent,
        instrument: selectedInstrument,
        trigger_type: "manual",
        execute_now: true,
      }),
    onSuccess: (detail) => {
      setStatusMessage(
        `Run ${detail.run.status}: ${detail.assessments.length} assessment(s), ${detail.approvals.length} approval proposal(s).`,
      );
      void queryClient.invalidateQueries({ queryKey: ["agent-runs"] });
      void queryClient.invalidateQueries({ queryKey: ["agent-assessments"] });
      void queryClient.invalidateQueries({ queryKey: ["agent-approvals"] });
    },
    onError: (err: Error) => {
      setStatusMessage(err.message);
    },
  });

  const decisionMutation = useMutation({
    mutationFn: ({
      approvalId,
      decision,
    }: {
      approvalId: string;
      decision: "approved_by_human" | "rejected_by_human";
    }) => quantApiClient.decideAgentApproval(approvalId, { decision }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["agent-approvals"] });
      void queryClient.invalidateQueries({ queryKey: ["agent-runs"] });
    },
    onError: (err: Error) => {
      setStatusMessage(err.message);
    },
  });

  const obs = runsQuery.data?.observability;
  const runs = runsQuery.data?.runs ?? [];
  const assessments = assessmentsQuery.data?.assessments ?? [];
  const approvals = approvalsQuery.data?.approvals ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-slate-100">
            <Bot className="h-6 w-6 text-sky-400" />
            AI Research Desk
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Strictly advisory 6-agent workforce with secret firewall, read-only tool allowlists,
            and human-approval queue. No agent can place orders or override risk limits.
          </p>
        </div>
        <Badge variant="default">Phase 6 Live</Badge>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Runs (7d)</CardDescription>
            <CardTitle className="text-2xl">{obs ? obs.total_runs : "—"}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">
            {obs ? `${obs.succeeded_runs} succeeded · ${obs.failed_runs} failed` : "Sign in to inspect"}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Avg Latency</CardDescription>
            <CardTitle className="text-2xl">
              {obs?.avg_latency_ms != null ? `${obs.avg_latency_ms} ms` : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">Bounded 60s timeout cap</CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Daily Token Budget</CardDescription>
            <CardTitle className="text-2xl">
              {obs ? `${obs.tokens_used_today.toLocaleString()} / ${obs.daily_token_budget.toLocaleString()}` : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">Enforces 429 on budget cap</CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Pending Human Approvals</CardDescription>
            <CardTitle className="text-2xl">{obs ? obs.pending_approvals : "—"}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-400">Owner / Trader review required</CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Run Bounded Advisory Briefing</CardTitle>
          <CardDescription>
            Execute a specialized advisory agent against sanitized Phase 3/4 snapshots.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap items-end gap-3">
            <label className="flex flex-col gap-1 text-xs text-slate-400">
              Agent
              <select
                value={selectedAgent}
                onChange={(e) => setSelectedAgent(e.target.value as AgentName)}
                className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100"
              >
                {AGENT_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1 text-xs text-slate-400">
              Instrument
              <select
                value={selectedInstrument}
                onChange={(e) => setSelectedInstrument(e.target.value as "NIFTY" | "BANKNIFTY")}
                className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100"
              >
                <option value="NIFTY">NIFTY</option>
                <option value="BANKNIFTY">BANKNIFTY</option>
              </select>
            </label>

            <button
              type="button"
              onClick={() => runMutation.mutate()}
              disabled={runMutation.isPending}
              className="inline-flex items-center gap-2 rounded-md bg-sky-600 px-4 py-2 text-sm font-medium text-white hover:bg-sky-500 disabled:opacity-50"
            >
              <Play className="h-4 w-4" />
              {runMutation.isPending ? "Running..." : "Run Briefing"}
            </button>
          </div>
          {statusMessage && (
            <p className="text-xs text-sky-300" role="status">
              {statusMessage}
            </p>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Structured Assessments</CardTitle>
            <CardDescription>
              Verdicts are strictly advisory (never buy/sell execution commands).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {assessments.length === 0 ? (
              <p className="text-sm text-slate-400">
                No agent assessments recorded yet. Trigger a briefing above.
              </p>
            ) : (
              assessments.slice(0, 8).map((item) => (
                <div
                  key={item.id}
                  className="rounded-lg border border-slate-800 bg-slate-900/50 p-3 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-200">
                        {item.instrument}
                      </span>
                      <VerdictBadge verdict={item.verdict} />
                      <Badge variant="neutral">Confidence: {item.confidence_band}</Badge>
                    </div>
                    <span className="text-[11px] text-slate-500">
                      Quality: {item.data_quality}
                    </span>
                  </div>
                  <p className="text-sm text-slate-300">{item.summary}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldAlert className="h-4 w-4 text-amber-400" />
              Human Approval Queue
            </CardTitle>
            <CardDescription>
              Actionable proposals remain in pending_review until explicitly decided by a human.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {approvals.length === 0 ? (
              <p className="text-sm text-slate-400">No proposals waiting for human review.</p>
            ) : (
              approvals.slice(0, 8).map((item) => (
                <div
                  key={item.id}
                  className="rounded-lg border border-slate-800 bg-slate-900/50 p-3 space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs text-sky-300">{item.proposal_type}</span>
                    <Badge
                      variant={
                        item.status === "approved_by_human"
                          ? "success"
                          : item.status === "rejected_by_human"
                            ? "danger"
                            : "warning"
                      }
                    >
                      {item.status}
                    </Badge>
                  </div>
                  <pre className="overflow-x-auto rounded bg-slate-950/70 p-2 text-[11px] text-slate-300">
                    {JSON.stringify(item.payload_json, null, 2)}
                  </pre>
                  {item.status === "pending_review" && (
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          decisionMutation.mutate({
                            approvalId: item.id,
                            decision: "approved_by_human",
                          })
                        }
                        className="inline-flex items-center gap-1 rounded bg-emerald-600/80 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-500"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          decisionMutation.mutate({
                            approvalId: item.id,
                            decision: "rejected_by_human",
                          })
                        }
                        className="inline-flex items-center gap-1 rounded bg-rose-600/80 px-2.5 py-1 text-xs font-medium text-white hover:bg-rose-500"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Reject
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Recent Agent Runs</CardTitle>
          <CardDescription>
            Full audit log with model ID, prompt version, latency, and SHA-256 input snapshot hash.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {runs.length === 0 ? (
            <p className="text-sm text-slate-400">No runs recorded yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Agent</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Model / Prompt</th>
                    <th className="py-2 pr-3">Tokens (in/out)</th>
                    <th className="py-2 pr-3">Latency</th>
                    <th className="py-2">Input Hash</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 text-slate-300">
                  {runs.slice(0, 10).map((run) => (
                    <tr key={run.id}>
                      <td className="py-2 pr-3 font-mono">{run.agent_name}</td>
                      <td className="py-2 pr-3">
                        <Badge
                          variant={
                            run.status === "succeeded"
                              ? "success"
                              : run.status === "failed" || run.status === "timed_out"
                                ? "danger"
                                : "neutral"
                          }
                        >
                          {run.status}
                        </Badge>
                      </td>
                      <td className="py-2 pr-3">
                        {run.model_id} · {run.prompt_version}
                      </td>
                      <td className="py-2 pr-3">
                        {run.token_input ?? 0} / {run.token_output ?? 0}
                      </td>
                      <td className="py-2 pr-3">
                        {run.latency_ms != null ? `${run.latency_ms} ms` : "—"}
                      </td>
                      <td className="py-2 font-mono text-slate-500">
                        {run.input_snapshot_hash.slice(0, 12)}…
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
