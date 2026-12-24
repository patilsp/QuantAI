"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUpRight,
  Bot,
  Check,
  Play,
  Sparkles,
  X,
} from "lucide-react";
import type { AgentName, AgentRunDetailView } from "@quant-ai/api-contracts";
import { VerdictBadge } from "@/components/agents/verdict-badge";
import { Badge } from "@/components/ui/badge";
import { Button, IconButton } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { Skeleton } from "@/components/ui/skeleton";
import { Callout, StateMessage } from "@/components/ui/state-message";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { useToast } from "@/components/ui/toast";
import {
  useWorkspace,
  type AssistantTab,
} from "@/components/providers/workspace-provider";
import { agentLabel } from "@/lib/agents";
import { quantApiClient } from "@/lib/api-client";
import { errorMessage, isUnauthorized } from "@/lib/api-errors";
import { partitionActions, type AssistantAction } from "@/lib/assistant-actions";
import {
  agentApprovalsQuery,
  agentRunsQuery,
  queryKeys,
} from "@/lib/queries";
import { useMediaQuery } from "@/lib/use-media-query";
import { cn, formatIstTime, humanize } from "@/lib/utils";

function runTone(status: string): "pos" | "warn" | "neg" | "info" | "neutral" {
  if (status === "succeeded") return "pos";
  if (status === "running" || status === "queued") return "info";
  if (status === "failed" || status === "timed_out") return "neg";
  return "neutral";
}

function AssistantBody() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { notify } = useToast();
  const {
    context,
    assistantTab,
    setAssistantTab,
    closeAssistant,
    agentIntent,
    clearAgentIntent,
  } = useWorkspace();

  const [lastResult, setLastResult] = useState<AgentRunDetailView | null>(null);
  const [decidingId, setDecidingId] = useState<string | null>(null);

  const runsQuery = useQuery(agentRunsQuery());
  const approvalsQuery = useQuery(agentApprovalsQuery());

  const runMutation = useMutation({
    mutationFn: (agent: AgentName) =>
      quantApiClient.runAgentBriefing({
        agent_name: agent,
        instrument: context.instrument,
        trigger_type: "manual",
        execute_now: true,
      }),
    onSuccess: (detail) => {
      setLastResult(detail);
      notify(`${agentLabel(detail.run.agent_name)}: ${humanize(detail.run.status)}.`, "success");
      void queryClient.invalidateQueries({ queryKey: queryKeys.agentRuns });
      void queryClient.invalidateQueries({ queryKey: queryKeys.agentAssessments });
      void queryClient.invalidateQueries({ queryKey: queryKeys.agentApprovals });
    },
    onError: (err) => {
      notify(errorMessage(err), "error");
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
    onMutate: ({ approvalId }) => setDecidingId(approvalId),
    onSuccess: (_data, vars) => {
      notify(
        vars.decision === "approved_by_human"
          ? "Proposal approved."
          : "Proposal rejected.",
        "success",
      );
      void queryClient.invalidateQueries({ queryKey: queryKeys.agentApprovals });
      void queryClient.invalidateQueries({ queryKey: queryKeys.agentRuns });
    },
    onError: (err) => {
      notify(errorMessage(err), "error");
    },
    onSettled: () => setDecidingId(null),
  });

  // Execute agent intent triggered from Command Palette or another page
  useEffect(() => {
    if (!agentIntent) return;
    const { agent } = agentIntent;
    clearAgentIntent();
    runMutation.mutate(agent);
  }, [agentIntent, clearAgentIntent, runMutation]);

  const pendingApprovals = (approvalsQuery.data?.approvals ?? []).filter(
    (a) => a.status === "pending_review",
  );
  const runs = runsQuery.data?.runs ?? [];
  const { relevant, other } = partitionActions(context.route);
  const unauthenticated = isUnauthorized(runsQuery.error) || isUnauthorized(approvalsQuery.error);

  function triggerAction(action: AssistantAction) {
    if (action.agent) {
      runMutation.mutate(action.agent);
    } else if (action.tab) {
      setAssistantTab(action.tab);
    } else if (action.href) {
      router.push(action.href);
    }
  }

  const tabs: { id: AssistantTab; label: string; count?: number }[] = [
    { id: "actions", label: "Actions" },
    { id: "runs", label: "Runs", count: runs.length || undefined },
    { id: "approvals", label: "Approvals", count: pendingApprovals.length || undefined },
  ];

  return (
    <div className="flex h-full flex-col bg-canvas text-ink">
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <div className="flex items-center gap-2">
          <Sparkles aria-hidden="true" className="h-4 w-4 text-accent-text" />
          <span className="text-sm font-semibold">AI Assistant</span>
        </div>
        <div className="flex items-center gap-1">
          <Link
            href="/agents"
            className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs text-ink-2 hover:bg-hover hover:text-ink"
          >
            Full workspace
            <ArrowUpRight className="h-3 w-3" />
          </Link>
          <IconButton label="Close AI assistant" onClick={closeAssistant}>
            <X className="h-4 w-4" />
          </IconButton>
        </div>
      </div>

      {/* Typed context strip */}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line bg-surface px-4 py-2 text-xs text-ink-2">
        <span>
          Page: <strong className="font-medium text-ink">{context.pageLabel}</strong>
        </span>
        <span>
          Instrument: <strong className="font-medium text-ink">{context.instrument}</strong>
        </span>
        {context.selection ? (
          <span className="truncate">
            Selection:{" "}
            <strong className="font-medium text-ink">
              {context.selection.kind === "option_chain"
                ? `${context.selection.underlying} ${context.selection.expiry ?? "latest"}`
                : context.selection.kind === "research_item"
                  ? context.selection.title
                  : context.selection.label}
            </strong>
          </span>
        ) : null}
      </div>

      {/* Tabs */}
      <div role="tablist" aria-label="Assistant views" className="flex border-b border-line px-3">
        {tabs.map((tab) => {
          const active = assistantTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setAssistantTab(tab.id)}
              className={cn(
                "relative flex items-center gap-1.5 px-3 py-2 text-xs font-medium transition-colors",
                active
                  ? "text-ink after:absolute after:inset-x-2 after:bottom-0 after:h-0.5 after:bg-ink"
                  : "text-ink-2 hover:text-ink",
              )}
            >
              {tab.label}
              {tab.count ? (
                <span className="rounded bg-selected px-1.5 py-0.5 text-[11px] tabular-nums text-ink-2">
                  {tab.count}
                </span>
              ) : null}
            </button>
          );
        })}
      </div>

      {/* Scrollable body */}
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        <Callout tone="info">
          Advisory only. Agents cannot place orders or bypass the deterministic Risk Guardian.
        </Callout>

        {unauthenticated ? (
          <StateMessage
            tone="signin"
            title="Sign in to run agents"
            description="Agent briefings and human approvals require an authenticated session."
            action={
              <Link
                href="/login"
                className="inline-flex items-center rounded-md bg-accent px-3 py-1.5 text-xs font-medium text-accent-contrast"
              >
                Sign in
              </Link>
            }
          />
        ) : null}

        {assistantTab === "actions" && !unauthenticated ? (
          <>
            {runMutation.isPending ? (
              <div className="rounded-md border border-line bg-surface p-3 text-xs text-ink-2">
                <StatusIndicator tone="info" label="Running agent briefing..." />
              </div>
            ) : null}

            {lastResult ? (
              <div className="space-y-2 rounded-md border border-line p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-ink">
                    {agentLabel(lastResult.run.agent_name)} · AI-generated
                  </span>
                  <StatusIndicator
                    tone={runTone(lastResult.run.status)}
                    label={humanize(lastResult.run.status)}
                  />
                </div>
                {lastResult.assessments[0] ? (
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-2">
                      <VerdictBadge verdict={lastResult.assessments[0].verdict} />
                      <span className="text-xs text-ink-muted">
                        Confidence: {humanize(lastResult.assessments[0].confidence_band)}
                      </span>
                    </div>
                    <p className="text-xs leading-relaxed text-ink">
                      {lastResult.assessments[0].summary}
                    </p>
                  </div>
                ) : (
                  <p className="text-xs text-ink-2">
                    Run completed with no new assessment records.
                  </p>
                )}
              </div>
            ) : null}

            <div className="space-y-1">
              <div className="text-xs font-medium text-ink-muted">
                Contextual actions for {context.pageLabel}
              </div>
              {relevant.map((action) => (
                <button
                  key={action.id}
                  type="button"
                  disabled={runMutation.isPending && Boolean(action.agent)}
                  onClick={() => triggerAction(action)}
                  className="flex w-full items-start justify-between gap-2 rounded-md px-2.5 py-2 text-left transition-colors hover:bg-hover disabled:opacity-50"
                >
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-ink">{action.label}</div>
                    <div className="text-xs text-ink-2">{action.description}</div>
                  </div>
                  {action.agent ? (
                    <Play aria-hidden="true" className="mt-1 h-3.5 w-3.5 shrink-0 text-ink-muted" />
                  ) : (
                    <ArrowUpRight
                      aria-hidden="true"
                      className="mt-1 h-3.5 w-3.5 shrink-0 text-ink-muted"
                    />
                  )}
                </button>
              ))}
            </div>

            {other.length > 0 ? (
              <details className="border-t border-line pt-2">
                <summary className="cursor-pointer text-xs font-medium text-ink-2 hover:text-ink">
                  Other actions ({other.length})
                </summary>
                <div className="mt-2 space-y-1">
                  {other.map((action) => (
                    <button
                      key={action.id}
                      type="button"
                      disabled={runMutation.isPending && Boolean(action.agent)}
                      onClick={() => triggerAction(action)}
                      className="flex w-full items-start justify-between gap-2 rounded-md px-2.5 py-1.5 text-left transition-colors hover:bg-hover disabled:opacity-50"
                    >
                      <div className="min-w-0">
                        <div className="text-xs font-medium text-ink">{action.label}</div>
                        <div className="text-[11px] text-ink-2">{action.description}</div>
                      </div>
                    </button>
                  ))}
                </div>
              </details>
            ) : null}
          </>
        ) : null}

        {assistantTab === "runs" && !unauthenticated ? (
          runsQuery.isPending ? (
            <div className="space-y-2">
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
            </div>
          ) : runs.length === 0 ? (
            <StateMessage
              tone="empty"
              title="No agent runs yet"
              description="Use Actions to run a briefing on the current instrument."
            />
          ) : (
            <ul className="divide-y divide-line">
              {runs.slice(0, 12).map((run) => (
                <li key={run.id} className="py-2.5 first:pt-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-1.5 text-xs font-medium text-ink">
                      <Bot aria-hidden="true" className="h-3.5 w-3.5 text-ink-muted" />
                      {agentLabel(run.agent_name)}
                    </span>
                    <StatusIndicator tone={runTone(run.status)} label={humanize(run.status)} />
                  </div>
                  <div className="mt-1 flex flex-wrap gap-x-3 text-[11px] text-ink-muted tabular-nums">
                    <span>{formatIstTime(run.started_at)}</span>
                    {run.latency_ms !== null ? <span>{run.latency_ms} ms</span> : null}
                    {run.error_code ? (
                      <span className="text-neg">Error: {run.error_code}</span>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>
          )
        ) : null}

        {assistantTab === "approvals" && !unauthenticated ? (
          approvalsQuery.isPending ? (
            <div className="space-y-2">
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-full" />
            </div>
          ) : pendingApprovals.length === 0 ? (
            <StateMessage
              tone="empty"
              title="No pending approvals"
              description="Proposals from agents requiring human sign-off appear here."
            />
          ) : (
            <ul className="space-y-3">
              {pendingApprovals.map((item) => {
                const busy = decidingId === item.id;
                return (
                  <li key={item.id} className="rounded-md border border-line p-3">
                    <div className="flex items-center justify-between gap-2">
                      <Badge variant="warning">{humanize(item.proposal_type)}</Badge>
                      <span className="text-[11px] text-ink-muted">
                        {formatIstTime(item.created_at)}
                      </span>
                    </div>
                    <p className="mt-2 text-xs text-ink-2">
                      {typeof item.payload_json.rationale === "string"
                        ? item.payload_json.rationale
                        : typeof item.payload_json.hypothesis_title === "string"
                          ? item.payload_json.hypothesis_title
                          : JSON.stringify(item.payload_json).slice(0, 140)}
                    </p>
                    <div className="mt-2.5 flex items-center gap-2">
                      <Button
                        size="sm"
                        variant="primary"
                        disabled={busy}
                        onClick={() =>
                          decisionMutation.mutate({
                            approvalId: item.id,
                            decision: "approved_by_human",
                          })
                        }
                      >
                        <Check className="h-3.5 w-3.5" />
                        {busy ? "Saving..." : "Approve"}
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        disabled={busy}
                        onClick={() =>
                          decisionMutation.mutate({
                            approvalId: item.id,
                            decision: "rejected_by_human",
                          })
                        }
                      >
                        <X className="h-3.5 w-3.5" />
                        Reject
                      </Button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )
        ) : null}
      </div>
    </div>
  );
}

export function AssistantPanel() {
  const { assistantOpen, closeAssistant } = useWorkspace();
  const isDesktop = useMediaQuery("(min-width: 1024px)");

  if (!assistantOpen) return null;

  if (isDesktop) {
    return (
      <aside
        aria-label="AI Assistant"
        className="sticky top-0 h-dvh w-96 shrink-0 border-l border-line bg-canvas"
      >
        <AssistantBody />
      </aside>
    );
  }

  return (
    <Modal open={assistantOpen} onClose={closeAssistant} label="AI Assistant" side="right">
      <AssistantBody />
    </Modal>
  );
}
