"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Wrench, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { quantApiClient } from "@/lib/api-client";

export default function EngineeringAutonomyPage() {
  const queryClient = useQueryClient();

  const tasksQuery = useQuery({
    queryKey: ["engineering-tasks"],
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
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["engineering-tasks"] });
    },
  });

  const tasks = tasksQuery.data?.tasks ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-slate-100">
            <Wrench className="h-6 w-6 text-sky-400" />
            Engineering Autonomy Console
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Owner-only governance console for CI diagnosis, dependency audits, doc-drift findings,
            Draft PRs, and human-approved release checklists.
          </p>
        </div>
        <Badge variant="default">Phase 10 Live</Badge>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Autonomous Maintenance &amp; Release Queue</CardTitle>
          <CardDescription>
            Branch protection enforced: zero direct pushes to main; max 3 Draft PRs/day.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {tasksQuery.isError ? (
            <p className="text-sm text-amber-300">
              Owner Admin authentication required to inspect engineering autonomy tasks.
            </p>
          ) : tasks.length === 0 ? (
            <p className="text-sm text-slate-400">
              No autonomous maintenance tasks recorded yet.
            </p>
          ) : (
            tasks.map((task) => (
              <div
                key={task.id}
                className="rounded-lg border border-slate-800 bg-slate-900/50 p-3 space-y-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-sky-300">{task.task_type}</span>
                    <Badge
                      variant={
                        task.status === "approved" || task.status === "completed"
                          ? "success"
                          : task.status === "rejected" || task.status === "failed"
                            ? "danger"
                            : "warning"
                      }
                    >
                      {task.status}
                    </Badge>
                  </div>
                  <div className="flex items-center gap-3 text-xs">
                    {task.github_pr_url && (
                      <a
                        href={task.github_pr_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-sky-400 underline"
                      >
                        Draft PR
                      </a>
                    )}
                    {task.github_issue_url && (
                      <a
                        href={task.github_issue_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-slate-400 underline"
                      >
                        Issue
                      </a>
                    )}
                  </div>
                </div>
                <p className="text-sm text-slate-300">{task.summary}</p>
                {task.status === "awaiting_approval" && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        decisionMutation.mutate({ taskId: task.id, decision: "approved" })
                      }
                      className="inline-flex items-center gap-1 rounded bg-emerald-600/80 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-500"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Approve
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        decisionMutation.mutate({ taskId: task.id, decision: "rejected" })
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
  );
}
