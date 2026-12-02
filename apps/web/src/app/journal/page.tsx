"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, Plus } from "lucide-react";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { quantApiClient } from "@/lib/api-client";

export default function TradeJournalPage() {
  const queryClient = useQueryClient();
  const [setupTag, setSetupTag] = useState("vwap_pullback");
  const [executionMode, setExecutionMode] = useState<"paper" | "manual_live_log">("paper");
  const [rationale, setRationale] = useState("");
  const [emotionTag, setEmotionTag] = useState("disciplined");

  const journalQuery = useQuery({
    queryKey: ["trade-journal"],
    queryFn: quantApiClient.listJournalEntries,
    retry: false,
  });

  const createMutation = useMutation({
    mutationFn: () =>
      quantApiClient.createJournalEntry({
        execution_mode: executionMode,
        setup_tag: setupTag,
        rationale,
        emotion_tag: emotionTag,
      }),
    onSuccess: () => {
      setRationale("");
      void queryClient.invalidateQueries({ queryKey: ["trade-journal"] });
    },
  });

  const entries = journalQuery.data?.entries ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-slate-100">
            <BookOpen className="h-6 w-6 text-sky-400" />
            Trade Journal
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Structured per-user trade review log for paper trades and manually logged DhanHQ
            executions.
          </p>
        </div>
        <Badge variant="default">Phase 9 Live</Badge>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">New Journal Entry</CardTitle>
          <CardDescription>Record setup thesis, discipline notes, and post-trade review.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap gap-3">
            <select
              value={executionMode}
              onChange={(e) => setExecutionMode(e.target.value as "paper" | "manual_live_log")}
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100"
            >
              <option value="paper">Paper Trade</option>
              <option value="manual_live_log">Manual Live Log</option>
            </select>
            <input
              value={setupTag}
              onChange={(e) => setSetupTag(e.target.value)}
              placeholder="Setup tag (e.g. orb_breakout)"
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100"
            />
            <input
              value={emotionTag}
              onChange={(e) => setEmotionTag(e.target.value)}
              placeholder="Emotion tag"
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100"
            />
          </div>
          <textarea
            rows={3}
            value={rationale}
            onChange={(e) => setRationale(e.target.value)}
            placeholder="Describe market structure, VWAP/OI alignment, invalidation level, and review notes..."
            className="w-full rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100"
          />
          <button
            type="button"
            onClick={() => createMutation.mutate()}
            disabled={!rationale.trim() || createMutation.isPending}
            className="inline-flex items-center gap-1.5 rounded-md bg-sky-600 px-4 py-2 text-xs font-medium text-white hover:bg-sky-500 disabled:opacity-50"
          >
            <Plus className="h-3.5 w-3.5" />
            Save Journal Entry
          </button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Recent Entries</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {entries.length === 0 ? (
            <p className="text-sm text-slate-400">No journal entries logged yet.</p>
          ) : (
            entries.map((entry) => (
              <div
                key={entry.id}
                className="rounded-lg border border-slate-800 bg-slate-900/50 p-3 space-y-1.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Badge variant={entry.execution_mode === "paper" ? "default" : "warning"}>
                      {entry.execution_mode}
                    </Badge>
                    <span className="font-mono text-xs text-sky-300">{entry.setup_tag}</span>
                    {entry.emotion_tag && (
                      <Badge variant="neutral">{entry.emotion_tag}</Badge>
                    )}
                  </div>
                  <span className="text-[11px] text-slate-500">
                    {new Date(entry.created_at).toLocaleString()}
                  </span>
                </div>
                <p className="text-sm text-slate-300">{entry.rationale}</p>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
