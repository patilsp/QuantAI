"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, Plus, X } from "lucide-react";
import { Fragment, useMemo, useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { Callout, StateMessage } from "@/components/ui/state-message";
import { useToast } from "@/components/ui/toast";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import { journalQuery as journalQueryOptions, queryKeys } from "@/lib/queries";
import { cn, formatIstDateTime } from "@/lib/utils";

type ExecutionModeFilter = "all" | "paper" | "manual_live_log";

function executionModeLabel(mode: "paper" | "manual_live_log"): string {
  return mode === "paper" ? "Paper" : "Manual live log";
}

function excerpt(text: string, maxLength = 96): string {
  const singleLine = text.replace(/\s+/g, " ").trim();
  if (singleLine.length <= maxLength) return singleLine;
  return `${singleLine.slice(0, maxLength - 1)}\u2026`;
}

export default function TradeJournalPage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();

  // Create-entry drawer/toggle
  const [composerOpen, setComposerOpen] = useState(false);
  const [setupTag, setSetupTag] = useState("vwap_pullback");
  const [executionMode, setExecutionMode] = useState<"paper" | "manual_live_log">("paper");
  const [rationale, setRationale] = useState("");
  const [emotionTag, setEmotionTag] = useState("disciplined");
  const [createError, setCreateError] = useState<string | null>(null);

  // Filters & row expansion
  const [modeFilter, setModeFilter] = useState<ExecutionModeFilter>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const journalQuery = useQuery(journalQueryOptions());

  const createMutation = useMutation({
    mutationFn: () =>
      quantApiClient.createJournalEntry({
        execution_mode: executionMode,
        setup_tag: setupTag.trim(),
        rationale: rationale.trim(),
        emotion_tag: emotionTag.trim() || null,
      }),
    onMutate: () => {
      setCreateError(null);
    },
    onSuccess: (created) => {
      setRationale("");
      setComposerOpen(false);
      setExpandedId(created.id);
      notify("Journal entry saved.", "success");
      void queryClient.invalidateQueries({ queryKey: queryKeys.journal });
    },
    onError: (err: Error) => {
      setCreateError(err.message);
      notify(err.message, "error");
    },
  });

  const entries = useMemo(() => journalQuery.data?.entries ?? [], [journalQuery.data]);

  const filteredEntries = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return entries.filter((entry) => {
      if (modeFilter !== "all" && entry.execution_mode !== modeFilter) {
        return false;
      }
      if (!q) return true;
      return (
        entry.setup_tag.toLowerCase().includes(q) ||
        entry.rationale.toLowerCase().includes(q) ||
        (entry.emotion_tag?.toLowerCase().includes(q) ?? false) ||
        (entry.post_trade_notes?.toLowerCase().includes(q) ?? false)
      );
    });
  }, [entries, modeFilter, searchQuery]);

  function handleCreateSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!rationale.trim()) return;
    createMutation.mutate();
  }

  const isUnauthorized =
    journalQuery.error instanceof ApiClientError && journalQuery.error.status === 401;

  if (isUnauthorized) {
    return (
      <div>
        <PageHeader
          title="Trade journal"
          description="Structured per-user trade review log for paper trades and manually logged DhanHQ executions."
        />
        <StateMessage
          tone="signin"
          title="Sign in required"
          description="Sign in to read and record your trade journal entries."
          action={
            <Link
              href="/login"
              className="inline-flex h-8 items-center rounded-md bg-accent px-3 text-[13px] font-medium text-accent-contrast hover:opacity-90"
            >
              Sign in
            </Link>
          }
        />
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Trade journal"
        description="Structured per-user trade review log for paper trades and manually logged DhanHQ executions."
        meta={
          !journalQuery.isPending && journalQuery.isFetching ? (
            <span className="text-ink-muted">Updating</span>
          ) : null
        }
        actions={
          <Button
            variant={composerOpen ? "secondary" : "primary"}
            size="md"
            onClick={() => {
              setComposerOpen((open) => !open);
              setCreateError(null);
            }}
            aria-expanded={composerOpen}
            className="min-h-[44px] sm:min-h-0"
          >
            {composerOpen ? (
              <>
                <X aria-hidden="true" className="h-4 w-4" />
                Close
              </>
            ) : (
              <>
                <Plus aria-hidden="true" className="h-4 w-4" />
                New entry
              </>
            )}
          </Button>
        }
      />

      {composerOpen ? (
        <Section
          id="new-journal-entry"
          title="New entry"
          description="Record setup thesis, discipline notes, and post-trade review."
        >
          <form
            onSubmit={handleCreateSubmit}
            className="space-y-4 rounded-md border border-line bg-surface/40 p-4"
          >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="space-y-1">
                <label htmlFor="journal-mode" className="block text-xs font-medium text-ink-2">
                  Execution mode
                </label>
                <select
                  id="journal-mode"
                  value={executionMode}
                  onChange={(e) =>
                    setExecutionMode(e.target.value as "paper" | "manual_live_log")
                  }
                  className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm text-ink"
                >
                  <option value="paper">Paper</option>
                  <option value="manual_live_log">Manual live log</option>
                </select>
              </div>

              <div className="space-y-1">
                <label htmlFor="journal-setup" className="block text-xs font-medium text-ink-2">
                  Setup tag
                </label>
                <input
                  id="journal-setup"
                  type="text"
                  required
                  value={setupTag}
                  onChange={(e) => setSetupTag(e.target.value)}
                  placeholder="e.g. orb_breakout"
                  className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm text-ink"
                />
              </div>

              <div className="space-y-1">
                <label htmlFor="journal-emotion" className="block text-xs font-medium text-ink-2">
                  Emotion tag
                </label>
                <input
                  id="journal-emotion"
                  type="text"
                  value={emotionTag}
                  onChange={(e) => setEmotionTag(e.target.value)}
                  placeholder="e.g. disciplined"
                  className="h-9 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-sm text-ink"
                />
              </div>
            </div>

            <div className="space-y-1">
              <label htmlFor="journal-rationale" className="block text-xs font-medium text-ink-2">
                Rationale
              </label>
              <textarea
                id="journal-rationale"
                rows={4}
                required
                value={rationale}
                onChange={(e) => setRationale(e.target.value)}
                placeholder="Describe market structure, VWAP/OI alignment, invalidation level, and review notes..."
                className="w-full rounded-md border border-line-strong bg-canvas px-3 py-2 text-sm text-ink"
              />
            </div>

            {createError ? (
              <div role="alert">
                <Callout tone="danger">{createError}</Callout>
              </div>
            ) : null}

            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="submit"
                variant="primary"
                size="md"
                disabled={!rationale.trim() || createMutation.isPending}
                className="min-h-[44px] sm:min-h-0"
              >
                {createMutation.isPending ? "Saving\u2026" : "Save journal entry"}
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="md"
                disabled={createMutation.isPending}
                onClick={() => {
                  setComposerOpen(false);
                  setCreateError(null);
                }}
              >
                Cancel
              </Button>
            </div>
          </form>
        </Section>
      ) : null}

      <Section
        id="journal-entries"
        title="Entries"
        description="Select a row to expand the full rationale, post-trade notes, and linked paper position."
        action={
          <span className="tabular-nums text-ink-muted">
            {filteredEntries.length} of {entries.length}
          </span>
        }
      >
        {/* Filter bar */}
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <div role="group" aria-label="Filter by execution mode" className="flex items-center gap-1">
            {(
              [
                { value: "all", label: "All" },
                { value: "paper", label: "Paper" },
                { value: "manual_live_log", label: "Manual live log" },
              ] as const
            ).map((option) => (
              <Button
                key={option.value}
                variant={modeFilter === option.value ? "primary" : "secondary"}
                size="sm"
                aria-pressed={modeFilter === option.value}
                onClick={() => setModeFilter(option.value)}
              >
                {option.label}
              </Button>
            ))}
          </div>

          <div className="ml-auto w-full sm:w-64">
            <label htmlFor="journal-search" className="sr-only">
              Filter journal entries
            </label>
            <input
              id="journal-search"
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter by setup, emotion, or text\u2026"
              className="h-8 w-full rounded-md border border-line-strong bg-canvas px-2.5 text-xs text-ink placeholder:text-ink-muted"
            />
          </div>
        </div>

        {journalQuery.isPending ? (
          <div className="space-y-2">
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
          </div>
        ) : journalQuery.isError ? (
          <StateMessage
            tone="error"
            title="Could not load trade journal"
            description={journalQuery.error.message}
            action={
              <Button size="sm" onClick={() => void journalQuery.refetch()}>
                Retry
              </Button>
            }
          />
        ) : entries.length === 0 ? (
          <StateMessage
            tone="empty"
            title="No journal entries yet"
            description="Log your first paper trade or manual DhanHQ execution using New entry."
          />
        ) : filteredEntries.length === 0 ? (
          <StateMessage
            tone="empty"
            title="No matching entries"
            description="Adjust the execution mode or search filter to see other journal entries."
          />
        ) : (
          <div className="overflow-x-auto rounded-md border border-line">
            <table className="w-full border-collapse text-left text-sm">
              <thead className="sticky top-0 border-b border-line bg-surface text-xs text-ink-muted">
                <tr>
                  <th scope="col" className="w-8 px-2 py-2 font-medium">
                    <span className="sr-only">Expand</span>
                  </th>
                  <th scope="col" className="px-3 py-2 font-medium">Setup</th>
                  <th scope="col" className="px-3 py-2 font-medium">Mode</th>
                  <th scope="col" className="px-3 py-2 font-medium">Rationale</th>
                  <th scope="col" className="px-3 py-2 font-medium">Emotion</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">Logged (IST)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {filteredEntries.map((entry) => {
                  const isExpanded = expandedId === entry.id;
                  return (
                    <Fragment key={entry.id}>
                      <tr
                        onClick={() =>
                          setExpandedId((prev) => (prev === entry.id ? null : entry.id))
                        }
                        aria-expanded={isExpanded}
                        className={cn(
                          "cursor-pointer transition-colors hover:bg-hover",
                          isExpanded && "bg-selected",
                        )}
                      >
                        <td className="px-2 py-2.5 text-ink-muted">
                          {isExpanded ? (
                            <ChevronDown aria-hidden="true" className="h-4 w-4" />
                          ) : (
                            <ChevronRight aria-hidden="true" className="h-4 w-4" />
                          )}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2.5 font-mono text-xs font-medium text-ink">
                          {entry.setup_tag}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2.5">
                          <Badge variant={entry.execution_mode === "paper" ? "default" : "warning"}>
                            {executionModeLabel(entry.execution_mode)}
                          </Badge>
                        </td>
                        <td className="max-w-md px-3 py-2.5 text-ink-2">
                          {excerpt(entry.rationale)}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2.5">
                          {entry.emotion_tag ? (
                            <Badge variant="neutral">{entry.emotion_tag}</Badge>
                          ) : (
                            <span className="text-xs text-ink-muted">\u2014</span>
                          )}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2.5 text-right text-xs tabular-nums text-ink-2">
                          {formatIstDateTime(entry.created_at)}
                        </td>
                      </tr>

                      {isExpanded ? (
                        <tr className="bg-surface/40">
                          <td colSpan={6} className="px-6 py-4">
                            <article className="max-w-3xl space-y-4">
                              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-muted">
                                <span>
                                  Mode:{" "}
                                  <strong className="font-medium text-ink">
                                    {executionModeLabel(entry.execution_mode)}
                                  </strong>
                                </span>
                                <span>
                                  Created:{" "}
                                  <span className="tabular-nums text-ink-2">
                                    {formatIstDateTime(entry.created_at)}
                                  </span>
                                </span>
                                <span>
                                  Updated:{" "}
                                  <span className="tabular-nums text-ink-2">
                                    {formatIstDateTime(entry.updated_at)}
                                  </span>
                                </span>
                              </div>

                              <div className="space-y-1">
                                <h3 className="text-xs font-semibold text-ink-2">Rationale</h3>
                                <p className="whitespace-pre-wrap text-sm leading-relaxed text-ink">
                                  {entry.rationale}
                                </p>
                              </div>

                              <div className="space-y-1">
                                <h3 className="text-xs font-semibold text-ink-2">
                                  Post-trade notes
                                </h3>
                                <p className="whitespace-pre-wrap text-sm leading-relaxed text-ink-2">
                                  {entry.post_trade_notes ? entry.post_trade_notes : "\u2014"}
                                </p>
                              </div>

                              <div className="space-y-1">
                                <h3 className="text-xs font-semibold text-ink-2">
                                  Linked paper position
                                </h3>
                                {entry.paper_position_id ? (
                                  <p className="text-xs">
                                    <Link
                                      href="/paper"
                                      className="font-mono text-accent-text underline-offset-2 hover:underline"
                                    >
                                      {entry.paper_position_id}
                                    </Link>
                                  </p>
                                ) : (
                                  <p className="text-xs text-ink-muted">\u2014</p>
                                )}
                              </div>
                            </article>
                          </td>
                        </tr>
                      ) : null}
                    </Fragment>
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
