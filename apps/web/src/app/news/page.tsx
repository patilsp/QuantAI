"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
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

function impactVariant(level: string): "danger" | "warning" | "neutral" {
  if (level === "high") return "danger";
  if (level === "medium") return "warning";
  return "neutral";
}

function tierVariant(tier: string): "success" | "default" | "neutral" {
  if (tier === "official") return "success";
  if (tier === "tier1_wire") return "default";
  return "neutral";
}

function formatIstDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "—";
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(dt);
}

export default function NewsIntelligencePage() {
  const [instrumentFilter, setInstrumentFilter] = useState<string>("");
  const [impactFilter, setImpactFilter] = useState<string>("");

  const newsQuery = useQuery({
    queryKey: ["news-feed", instrumentFilter, impactFilter],
    queryFn: () =>
      quantApiClient.listNews({
        instrument: instrumentFilter || undefined,
        impact_level: impactFilter || undefined,
      }),
    refetchInterval: 30_000,
    retry: false,
  });

  if (newsQuery.isLoading) {
    return (
      <p className="text-sm text-slate-400">Loading verified financial news...</p>
    );
  }

  if (newsQuery.isError || !newsQuery.data) {
    return (
      <div className="mx-auto max-w-4xl space-y-4">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
            News Intelligence
          </h1>
          <Badge variant="warning">Sign-In Required</Badge>
        </div>
        <Card>
          <CardHeader>
            <CardTitle>Financial &amp; Official Announcements Feed</CardTitle>
            <CardDescription>
              Sign in to inspect deduplicated RBI, SEBI, NSE, and macro news with source provenance. No placeholder headlines are fabricated.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link
              href="/login"
              className="inline-flex rounded-md bg-sky-500 px-3.5 py-2 text-xs font-medium text-slate-950 hover:bg-sky-400"
            >
              Sign In
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  const items = newsQuery.data.items;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
            News Intelligence
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Source-verified, deduplicated Indian market &amp; macro catalysts tagged for NIFTY and BANKNIFTY.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            aria-label="Filter by instrument"
            value={instrumentFilter}
            onChange={(e) => setInstrumentFilter(e.target.value)}
            className="rounded-md border border-[var(--border)] bg-[#0c0f15] px-2.5 py-1.5 text-slate-200"
          >
            <option value="">All Instruments</option>
            <option value="NIFTY">NIFTY</option>
            <option value="BANKNIFTY">BANKNIFTY</option>
          </select>

          <select
            aria-label="Filter by impact level"
            value={impactFilter}
            onChange={(e) => setImpactFilter(e.target.value)}
            className="rounded-md border border-[var(--border)] bg-[#0c0f15] px-2.5 py-1.5 text-slate-200"
          >
            <option value="">All Impact Levels</option>
            <option value="high">High Impact</option>
            <option value="medium">Medium Impact</option>
            <option value="low">Low Impact</option>
          </select>
        </div>
      </div>

      {items.length === 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>No Ingested News Items Yet</CardTitle>
            <CardDescription>
              Run `workers/news-ingestion/main.py` with enabled official sources to populate verified announcements.
            </CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <Card key={item.id}>
              <CardHeader className="pb-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={tierVariant(item.source_tier)}>
                      {item.source_name} ({item.source_tier})
                    </Badge>
                    <Badge variant={impactVariant(item.impact_level)}>
                      Impact: {item.impact_level}
                    </Badge>
                    <Badge variant="neutral">{item.verification_status}</Badge>
                    {item.instruments.map((inst) => (
                      <Badge key={inst} variant="default">
                        {inst}
                      </Badge>
                    ))}
                  </div>
                  <span className="font-mono text-[11px] text-slate-400">
                    IST {formatIstDateTime(item.published_ts ?? item.received_ts)}
                  </span>
                </div>
                <CardTitle className="mt-2 text-base">
                  <a
                    href={item.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="hover:text-sky-300 hover:underline"
                  >
                    {item.title}
                  </a>
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-xs text-slate-400">
                {item.ai_summary && (
                  <div className="rounded-md border border-sky-500/20 bg-sky-500/5 p-3 text-slate-300">
                    <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-sky-400">
                      AI Summary — Verify Primary Source
                    </div>
                    {item.ai_summary}
                  </div>
                )}
                <div className="flex items-center justify-between text-[11px] text-slate-500">
                  <span>Category: {item.category}</span>
                  <span>Corroborations: {item.corroboration_count}</span>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
