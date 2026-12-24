"use client";

import type { AgentName, AgentRunView, ApprovalStatusSchema } from "@quant-ai/api-contracts";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  Clock,
  Loader2,
  Play,
  ShieldAlert,
  Sparkles,
  XCircle,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import type { z } from "zod";
import { VerdictBadge } from "@/components/agents/verdict-badge";
import { useWorkspace } from "@/components/providers/workspace-provider";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { Callout, StateMessage } from "@/components/ui/state-message";
import { useToast } from "@/components/ui/toast";
import { AGENT_META, agentLabel } from "@/lib/agents";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import {
  agentApprovalsQuery,
  agentAssessmentsQuery,
  agentRunsQuery,
  queryKeys,
} from "@/lib/queries";
import { cn, formatIstDateTime, formatNumber, humanize } from "@/lib/utils";

type ApprovalStatus = z.infer<typeof ApprovalStatusSchema>;

const AGENT_ENTRIES = Object.entries(AGENT_META) as [
  AgentName,
  { label: string; summary: string },
][];

const RUN_STATUS_META: Record<
  AgentRunView["status"],
  { label: string; variant: "success" | "danger" | "warning" | "neutral" | "default" }
> = {
  queued: { label: "Queued", variant: "neutral" },
  running: { label: "Running", variant: "default" },
  succeeded: { label: "Succeeded", variant: "success" },
  failed: { label: "Failed", variant: "danger" },
  timed_out: { label: "Timed out", variant: "warning" },
  cancelled: { label: "Cancelled", variant: "neutral" },
};

const APPROVAL_STATUS_META: Record<
  ApprovalStatus,
  { label: string; variant: "success" | "danger" | "warning" | "neutral" }
> = {
  pending_review: { label: "Pending review", variant: "warning" },
  approved_by_human: { label: "Approved", variant: "success" },
  rejected_by_human: { label: "Rejected", variant: "danger" },
  expired: { label: "Expired", variant: "neutral" },
};

function isUnauthorized(error: unknown): boolean {
  return error instanceof ApiClientError && error.status === 401;
}

function extractPrimitiveEvidence(
  evidence: Record<string, unknown>,
): { key: string; value: string }[] {
  const rows: { key: string; value: string }[] = [];
  for (const [key, raw] of Object.entries(evidence)) {
    if (raw === null || raw === undefined) {
      rows.push({ key: humanize(key), value: "—" });
    } else if (typeof raw === "string") {
      rows.push({ key: humanize(key), value: raw });
    } else if (typeof raw === "number") {
      rows.push({ key: humanize(key), value: formatNumber(raw, Number.isInteger(raw) ? 0 : 2) });
    } else if (typeof raw === "boolean") {
      rows.push({ key: humanize(key), value: raw ? "Yes" : "No" });
    }
  }
  return rows;
}

export default function AgentsPage() {
  const queryClient = useQueryClient();
  const { instrument } = useWorkspace();
  const { notify } = useToast();

  const [runningAgent, setRunningAgent] = useState<AgentName | null>(null);
  const [runError, setRunError] = useState<string | null>(null);
  const [pendingDecision, setPendingDecision] = useState<{
    approvalId: string;
    decision: "approved_by_human" | "rejected_by_human";
  } | null>(null);
  const [approvalErrors, setApprovalErrors] = useState<Record<string, string>>({});

  const runsQuery = useQuery(agentRunsQuery());
  const assessmentsQuery = useQuery(agentAssessmentsQuery());
  const approvalsQuery = useQuery(agentApprovalsQuery());

  const runMutation = useMutation({
    mutationFn: (agentName: AgentName) =>
      quantApiClient.runAgentBriefing({
        agent_name: agentName,
        instrument,
        trigger_type: "manual",
        execute_now: true,
      }),
    onMutate: (agentName) => {
      setRunningAgent(agentName);
      setRunError(null);
    },
    onSuccess: (detail, agentName) => {
      const label = agentLabel(agentName);
      notify(
        `${label} (${instrument}): ${RUN_STATUS_META[detail.run.status].label} — ${detail.assessments.length} assessment(s), ${detail.approvals.length} approval proposal(s).`,
        detail.run.status === "failed" || detail.run.status === "timed_out" ? "error" : "success",
      );
      void queryClient.invalidateQueries({ queryKey: queryKeys.agentRuns });
      void queryClient.invalidateQueries({ queryKey: queryKeys.agentAssessments });
      void queryClient.invalidateQueries({ queryKey: queryKeys.agentApprovals });
    },
    onError: (err: Error, agentName) => {
      const msg = `${agentLabel(agentName)}: ${err.message}`;
      setRunError(msg);
      notify(msg, "error");
    },
    onSettled: () => {
      setRunningAgent(null);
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
    onMutate: (variables) => {
      setPendingDecision(variables);
      setApprovalErrors((prev) => {
        if (!(variables.approvalId in prev)) return prev;
        const next = { ...prev };
        delete next[variables.approvalId];
        return next;
      });
    },
    onSuccess: (_result, variables) => {
      const verb = variables.decision === "approved_by_human" ? "Approved" : "Rejected";
      notify(`Proposal ${verb.toLowerCase()} and recorded.`, "success");
      void queryClient.invalidateQueries({ queryKey: queryKeys.agentApprovals });
      void queryClient.invalidateQueries({ queryKey: queryKeys.agentRuns });
    },
    onError: (err: Error, variables) => {
      setApprovalErrors((prev) => ({ ...prev, [variables.approvalId]: err.message }));
      notify(err.message, "error");
    },
    onSettled: () => {
      setPendingDecision(null);
    },
  });

  const authError =
    isUnauthorized(runsQuery.error) ||
    isUnauthorized(assessmentsQuery.error) ||
    isUnauthorized(approvalsQuery.error);

  const obs = runsQuery.data?.observability;
  const runs = runsQuery.data?.runs ?? [];
  const assessments = assessmentsQuery.data?.assessments ?? [];
  const approvals = approvalsQuery.data?.approvals ?? [];
  const pendingCount = approvals.filter((item) => item.status === "pending_review").length;

  return (
    <div>
      <PageHeader
        title="AI Research Desk"
        description="Strictly advisory 6-agent workforce with secret firewall, read-only tool allowlists, and human-approval queue. No agent can place orders or override risk limits."
        meta={
          obs ? (
            <>
              <span>
                Runs (7d):{" "}
                <strong className="font-medium tabular-nums text-ink">{obs.total_runs}</strong>{" "}
                <span className="text-ink-muted">
                  ({obs.succeeded_runs} succeeded, {obs.failed_runs} failed)
                </span>
              </span>
              <span>
                Avg latency:{" "}
                <strong className="font-medium tabular-nums text-ink">
                  {obs.avg_latency_ms != null ? `${formatNumber(obs.avg_latency_ms, 0)} ms` : "—"}
                </strong>{" "}
                <span className="text-ink-muted">(60s cap)</span>
              </span>
              <span>
                Daily tokens:{" "}
                <strong className="font-medium tabular-nums text-ink">
                  {formatNumber(obs.tokens_used_today, 0)} / {formatNumber(obs.daily_token_budget, 0)}
                </strong>
              </span>
              <span>
                Pending approvals:{" "}
                <strong className="font-medium tabular-nums text-ink">{obs.pending_approvals}</strong>
              </span>
            </>
          ) : null
        }
      />

      {authError ? (
        <div className="border-t border-line py-5">
          <StateMessage
            tone="signin"
            title="Sign in to access the AI Research Desk"
            description="Advisory agent runs, assessments, and human approvals require an authenticated session."
            action={
              <Link href="/login" className={buttonVariants({ variant: "primary", size: "sm" })}>
                Sign in
              </Link>
            }
          />
        </div>
      ) : (
        <>
          <Section
            id="advisory-agents"
            title="Advisory Agents"
            description={`Run any specialized agent against sanitized snapshots for ${instrument}. Bounded 60s timeout cap; enforces 429 on daily token budget.`}
          >
            {runError ? (
              <Callout tone="danger" className="mb-3">
                {runError}
              </Callout>
            ) : null}

            <div className="divide-y divide-line rounded-md border border-line bg-canvas">
              {AGENT_ENTRIES.map(([agentName, meta]) => {
                const isThisRunning = runningAgent === agentName && runMutation.isPending;
                return (
                  <div
                    key={agentName}
                    className="flex flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-ink">{meta.label}</p>
                      <p className="mt-0.5 text-xs text-ink-2">{meta.summary}</p>
                    </div>
                    <Button
                      variant="secondary"
                      size="sm"
                      className="min-h-10 sm:min-h-7"
                      disabled={runMutation.isPending}
                      onClick={() => runMutation.mutate(agentName)}
                    >
                      {isThisRunning ? (
                        <>
                          <Loader2 aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />
                          <span>Running on {instrument}…</span>
                        </>
                      ) : (
                        <>
                          <Play aria-hidden="true" className="h-3.5 w-3.5" />
                          <span>Run on {instrument}</span>
                        </>
                      )}
                    </Button>
                  </div>
                );
              })}
            </div>
          </Section>

          <Section
            id="human-approvals"
            title="Human Approval Queue"
            description="Actionable proposals remain in pending_review until explicitly decided by a human. Owner / Trader review required."
            action={
              <div className="flex items-center gap-2">
                {approvalsQuery.isFetching && !approvalsQuery.isPending ? (
                  <span className="text-ink-muted">Updating</span>
                ) : null}
                {pendingCount > 0 ? (
                  <Badge variant="warning">
                    <ShieldAlert aria-hidden="true" className="h-3 w-3" />
                    <span>{pendingCount} pending</span>
                  </Badge>
                ) : null}
              </div>
            }
          >
            {approvalsQuery.isPending ? (
              <div className="space-y-2">
                <Skeleton className="h-16 w-full" />
                <Skeleton className="h-16 w-full" />
              </div>
            ) : approvalsQuery.isError ? (
              <StateMessage
                tone="error"
                title="Could not load approval queue"
                description={approvalsQuery.error.message}
                action={
                  <Button size="sm" onClick={() => void approvalsQuery.refetch()}>
                    Retry
                  </Button>
                }
              />
            ) : approvals.length === 0 ? (
              <StateMessage
                tone="empty"
                title="No proposals waiting for human review"
                description="When an advisory agent proposes an actionable change, it will appear here for explicit approval or rejection."
              />
            ) : (
              <div className="divide-y divide-line rounded-md border border-line bg-canvas">
                {approvals.slice(0, 12).map((item) => {
                  const statusMeta = APPROVAL_STATUS_META[item.status] ?? {
                    label: humanize(item.status),
                    variant: "neutral" as const,
                  };
                  const isDeciding = pendingDecision?.approvalId === item.id;
                  const errorText = approvalErrors[item.id];

                  return (
                    <div key={item.id} className="space-y-2.5 px-4 py-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs font-medium text-ink">
                            {item.proposal_type}
                          </span>
                          <Badge variant={statusMeta.variant}>{statusMeta.label}</Badge>
                        </div>
                        <span className="text-xs tabular-nums text-ink-muted">
                          {formatIstDateTime(item.created_at)}
                        </span>
                      </div>

                      <pre className="overflow-x-auto rounded border border-line bg-surface px-3 py-2 font-mono text-xs text-ink-2">
                        {JSON.stringify(item.payload_json, null, 2)}
                      </pre>

                      {item.review_note ? (
                        <p className="text-xs text-ink-2">
                          <span className="font-medium text-ink">Review note:</span>{" "}
                          {item.review_note}
                        </p>
                      ) : null}

                      {errorText ? (
                        <p role="alert" className="text-xs text-neg">
                          {errorText}
                        </p>
                      ) : null}

                      {item.status === "pending_review" ? (
                        <div className="flex flex-wrap items-center gap-2 pt-0.5">
                          <Button
                            variant="primary"
                            size="sm"
                            className="min-h-10 sm:min-h-7"
                            disabled={isDeciding}
                            onClick={() =>
                              decisionMutation.mutate({
                                approvalId: item.id,
                                decision: "approved_by_human",
                              })
                            }
                          >
                            {isDeciding && pendingDecision?.decision === "approved_by_human" ? (
                              <>
                                <Loader2 aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />
                                <span>Approving…</span>
                              </>
                            ) : (
                              <>
                                <CheckCircle2 aria-hidden="true" className="h-3.5 w-3.5" />
                                <span>Approve</span>
                              </>
                            )}
                          </Button>
                          <Button
                            variant="danger"
                            size="sm"
                            className="min-h-10 sm:min-h-7"
                            disabled={isDeciding}
                            onClick={() =>
                              decisionMutation.mutate({
                                approvalId: item.id,
                                decision: "rejected_by_human",
                              })
                            }
                          >
                            {isDeciding && pendingDecision?.decision === "rejected_by_human" ? (
                              <>
                                <Loader2 aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />
                                <span>Rejecting…</span>
                              </>
                            ) : (
                              <>
                                <XCircle aria-hidden="true" className="h-3.5 w-3.5" />
                                <span>Reject</span>
                              </>
                            )}
                          </Button>
                        </div>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            )}
          </Section>

          <Section
            id="assessments"
            title="Latest Assessments"
            description="Verdicts are strictly advisory (never buy/sell execution commands)."
            action={
              assessmentsQuery.isFetching && !assessmentsQuery.isPending ? (
                <span className="text-ink-muted">Updating</span>
              ) : null
            }
          >
            {assessmentsQuery.isPending ? (
              <div className="space-y-3">
                <Skeleton className="h-20 w-full" />
                <Skeleton className="h-20 w-full" />
              </div>
            ) : assessmentsQuery.isError ? (
              <StateMessage
                tone="error"
                title="Could not load assessments"
                description={assessmentsQuery.error.message}
                action={
                  <Button size="sm" onClick={() => void assessmentsQuery.refetch()}>
                    Retry
                  </Button>
                }
              />
            ) : assessments.length === 0 ? (
              <StateMessage
                tone="empty"
                title="No agent assessments recorded yet"
                description="Run an advisory agent above to generate a structured briefing."
              />
            ) : (
              <div className="divide-y divide-line">
                {assessments.slice(0, 10).map((item) => {
                  const evidenceRows = extractPrimitiveEvidence(item.evidence_json);
                  return (
                    <article key={item.id} className="space-y-2 py-4 first:pt-1">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs font-semibold text-ink">
                            {item.instrument}
                          </span>
                          <VerdictBadge verdict={item.verdict} />
                          <Badge variant="neutral">
                            Confidence: {humanize(item.confidence_band)}
                          </Badge>
                          <Badge variant="default">
                            <Sparkles aria-hidden="true" className="h-3 w-3" />
                            <span>AI-generated</span>
                          </Badge>
                        </div>
                        <div className="flex items-center gap-3 text-xs text-ink-muted">
                          <span>Quality: {humanize(item.data_quality)}</span>
                          <span className="tabular-nums">{formatIstDateTime(item.created_at)}</span>
                        </div>
                      </div>

                      <p className="text-sm leading-relaxed text-ink">{item.summary}</p>

                      {evidenceRows.length > 0 ? (
                        <dl className="flex flex-wrap gap-x-5 gap-y-1.5 pt-1 text-xs">
                          {evidenceRows.slice(0, 8).map((entry) => (
                            <div key={entry.key} className="flex items-baseline gap-1.5">
                              <dt className="text-ink-muted">{entry.key}:</dt>
                              <dd className="font-mono text-ink-2">{entry.value}</dd>
                            </div>
                          ))}
                        </dl>
                      ) : null}
                    </article>
                  );
                })}
              </div>
            )}
          </Section>

          <Section
            id="execution-history"
            title="Execution History"
            description="Full audit log with model ID, prompt version, latency, tokens, and error codes."
            action={
              runsQuery.isFetching && !runsQuery.isPending ? (
                <span className="text-ink-muted">Updating</span>
              ) : null
            }
          >
            {runsQuery.isPending ? (
              <div className="space-y-2">
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-9 w-full" />
              </div>
            ) : runsQuery.isError ? (
              <StateMessage
                tone="error"
                title="Could not load execution history"
                description={runsQuery.error.message}
                action={
                  <Button size="sm" onClick={() => void runsQuery.refetch()}>
                    Retry
                  </Button>
                }
              />
            ) : runs.length === 0 ? (
              <StateMessage
                tone="empty"
                title="No runs recorded yet"
                description="Agent executions and their audit metadata will appear here."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[680px] border-collapse text-left text-xs">
                  <thead className="sticky top-0 border-b border-line bg-canvas text-ink-muted">
                    <tr>
                      <th scope="col" className="py-2 pr-3 font-medium">
                        Agent
                      </th>
                      <th scope="col" className="py-2 pr-3 font-medium">
                        Status
                      </th>
                      <th scope="col" className="py-2 pr-3 font-medium">
                        Started (IST)
                      </th>
                      <th scope="col" className="py-2 pr-3 text-right font-medium">
                        Latency
                      </th>
                      <th scope="col" className="py-2 pr-3 text-right font-medium">
                        Tokens (in / out)
                      </th>
                      <th scope="col" className="py-2 font-medium">
                        Error
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line text-ink">
                    {runs.slice(0, 15).map((run) => {
                      const statusMeta = RUN_STATUS_META[run.status] ?? {
                        label: humanize(run.status),
                        variant: "neutral" as const,
                      };
                      const tokensDisplay =
                        run.token_input != null || run.token_output != null
                          ? `${run.token_input != null ? formatNumber(run.token_input, 0) : "—"} / ${
                              run.token_output != null ? formatNumber(run.token_output, 0) : "—"
                            }`
                          : "—";

                      return (
                        <tr key={run.id} className="hover:bg-hover">
                          <td className="py-2.5 pr-3">
                            <div className="font-medium text-ink">{agentLabel(run.agent_name)}</div>
                            <div className="font-mono text-[11px] text-ink-muted">
                              {run.model_id} · {run.prompt_version}
                            </div>
                          </td>
                          <td className="py-2.5 pr-3">
                            <Badge variant={statusMeta.variant}>
                              {run.status === "running" ? (
                                <Loader2 aria-hidden="true" className="h-3 w-3 animate-spin" />
                              ) : run.status === "queued" ? (
                                <Clock aria-hidden="true" className="h-3 w-3" />
                              ) : null}
                              <span>{statusMeta.label}</span>
                            </Badge>
                          </td>
                          <td className="py-2.5 pr-3 tabular-nums text-ink-2">
                            {formatIstDateTime(run.started_at)}
                          </td>
                          <td className="py-2.5 pr-3 text-right tabular-nums text-ink-2">
                            {run.latency_ms != null ? `${formatNumber(run.latency_ms, 0)} ms` : "—"}
                          </td>
                          <td className="py-2.5 pr-3 text-right tabular-nums text-ink-2">
                            {tokensDisplay}
                          </td>
                          <td
                            className={cn(
                              "py-2.5 font-mono",
                              run.error_code ? "text-neg" : "text-ink-muted",
                            )}
                          >
                            {run.error_code ?? "—"}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </Section>
        </>
      )}
    </div>
  );
}
