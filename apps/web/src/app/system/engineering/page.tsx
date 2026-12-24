"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { StateMessage } from "@/components/ui/state-message";
import { StatusIndicator, type StatusTone } from "@/components/ui/status-indicator";
import { useToast } from "@/components/ui/toast";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import { humanize } from "@/lib/utils";

const ENGINEERING_TASKS_KEY = ["engineering-tasks"] as const;

function mapTaskStatus(status: string): { tone: StatusTone; label: string } {
  if (status === "approved" || status === "completed") {
    return { tone: "pos", label: humanize(status) };
  }
  if (status === "rejected" || status === "failed") {
    return { tone: "neg", label: humanize(status) };
  }
  if (status === "awaiting_approval") {
    return { tone: "warn", label: "Awaiting approval" };
  }
  return { tone: "neutral", label: humanize(status) };
}

export default function EngineeringAutonomyPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();
  const [pendingDecision, setPendingDecision] = useState<{
    taskId: string;
    decision: "approved" | "rejected";
  } | null>(null);

  const tasksQuery = useQuery({
    queryKey: ENGINEERING_TASKS_KEY,
    queryFn: quantApiClient.listEngineeringTasks,
    refetchInterval: 30_000,
    retry: false,
  });

  const decisionMutation = useMutation({
    mutationFn: ({
      taskId,
      decision,
    }: {
      taskId: string;
      decision: "approved" | "rejected";
    }) => quantApiClient.decideEngineeringTask(taskId, decision),
    onMutate: (variables) => {
      setPendingDecision(variables);
    },
    onSuccess: async (_data, variables) => {
      notify(
        `Task ${variables.decision === "approved" ? "approved" : "rejected"}.`,
        "success",
      );
      await queryClient.invalidateQueries({ queryKey: ENGINEERING_TASKS_KEY });
    },
    onError: (err) => {
      notify(
        err instanceof ApiClientError
          ? err.message
          : "Failed to record decision.",
        "error",
      );
    },
    onSettled: () => {
      setPendingDecision(null);
    },
  });

  const tasks = tasksQuery.data?.tasks ?? [];
  const isUnauthorized =
    tasksQuery.error instanceof ApiClientError && tasksQuery.error.status === 401;
  const isForbidden =
    tasksQuery.error instanceof ApiClientError && tasksQuery.error.status === 403;

  return (
    <div>
      <PageHeader
        title="Engineering autonomy"
        description="Owner-only governance queue for CI diagnosis, dependency audits, doc-drift findings, Draft PRs, and release checklists."
        meta={
          tasksQuery.isFetching && !tasksQuery.isPending ? (
            <span>Updating</span>
          ) : undefined
        }
        actions={
          <Button
            size="sm"
            onClick={() => void tasksQuery.refetch()}
            disabled={tasksQuery.isFetching}
          >
            Refresh
          </Button>
        }
      />

      <Section
        id="maintenance-queue"
        title="Maintenance & release queue"
        description="Branch protection enforced: zero direct pushes to main; max 3 Draft PRs/day."
      >
        {tasksQuery.isPending ? (
          <div className="space-y-2">
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
          </div>
        ) : tasksQuery.isError ? (
          <StateMessage
            tone={isUnauthorized ? "signin" : isForbidden ? "unavailable" : "error"}
            title={
              isUnauthorized
                ? "Sign in required"
                : isForbidden
                  ? "Owner access required"
                  : "Unable to load engineering tasks"
            }
            description={
              isUnauthorized || isForbidden
                ? "Owner Admin authentication is required to inspect engineering autonomy tasks."
                : tasksQuery.error instanceof ApiClientError
                  ? tasksQuery.error.message
                  : "Request failed."
            }
            action={
              isUnauthorized ? (
                <Link
                  href="/login"
                  className="inline-flex h-8 items-center rounded-md bg-accent px-3 text-[13px] font-medium text-accent-contrast hover:opacity-90"
                >
                  Go to sign in
                </Link>
              ) : !isForbidden ? (
                <Button size="sm" onClick={() => void tasksQuery.refetch()}>
                  Retry
                </Button>
              ) : undefined
            }
          />
        ) : tasks.length === 0 ? (
          <StateMessage
            tone="empty"
            title="No maintenance tasks recorded"
            description="Autonomous CI diagnosis, dependency audits, and Draft PR proposals will appear here."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-line text-xs font-medium text-ink-2">
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Task
                  </th>
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Status
                  </th>
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Summary
                  </th>
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Links
                  </th>
                  <th scope="col" className="py-2 text-right font-medium">
                    Decision
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {tasks.map((task) => {
                  const status = mapTaskStatus(task.status);
                  const isPendingThis = pendingDecision?.taskId === task.id;
                  return (
                    <tr key={task.id} className="align-top hover:bg-hover/50">
                      <td className="py-2.5 pr-4 font-mono text-xs text-ink">
                        {task.task_type}
                      </td>
                      <td className="py-2.5 pr-4 whitespace-nowrap">
                        <StatusIndicator tone={status.tone} label={status.label} />
                      </td>
                      <td className="py-2.5 pr-4 text-sm text-ink-2">
                        <p>{task.summary}</p>
                        <details className="mt-1 text-xs text-ink-muted">
                          <summary className="cursor-pointer hover:text-ink-2">
                            Diagnostics
                          </summary>
                          <div className="mt-1 font-mono text-[11px] text-ink-2">
                            Task ID: {task.id}
                          </div>
                        </details>
                      </td>
                      <td className="py-2.5 pr-4 whitespace-nowrap text-xs">
                        <div className="flex items-center gap-3">
                          {task.github_pr_url ? (
                            <a
                              href={task.github_pr_url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-accent-text underline hover:opacity-80"
                            >
                              Draft PR
                            </a>
                          ) : null}
                          {task.github_issue_url ? (
                            <a
                              href={task.github_issue_url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-ink-2 underline hover:text-ink"
                            >
                              Issue
                            </a>
                          ) : null}
                          {!task.github_pr_url && !task.github_issue_url ? (
                            <span className="text-ink-muted">—</span>
                          ) : null}
                        </div>
                      </td>
                      <td className="py-2.5 text-right whitespace-nowrap">
                        {task.status === "awaiting_approval" ? (
                          <div className="inline-flex items-center gap-1.5">
                            <Button
                              size="sm"
                              variant="primary"
                              disabled={isPendingThis}
                              onClick={() =>
                                decisionMutation.mutate({
                                  taskId: task.id,
                                  decision: "approved",
                                })
                              }
                            >
                              {isPendingThis &&
                              pendingDecision.decision === "approved"
                                ? "Approving..."
                                : "Approve"}
                            </Button>
                            <Button
                              size="sm"
                              variant="danger"
                              disabled={isPendingThis}
                              onClick={() =>
                                decisionMutation.mutate({
                                  taskId: task.id,
                                  decision: "rejected",
                                })
                              }
                            >
                              {isPendingThis &&
                              pendingDecision.decision === "rejected"
                                ? "Rejecting..."
                                : "Reject"}
                            </Button>
                          </div>
                        ) : (
                          <span className="text-xs text-ink-muted">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </div>
  );
}
