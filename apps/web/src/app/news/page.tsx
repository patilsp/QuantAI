"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { StateMessage } from "@/components/ui/state-message";
import { useToast } from "@/components/ui/toast";
import { ApiClientError, quantApiClient } from "@/lib/api-client";
import { authMeQuery } from "@/lib/queries";
import { cn, formatIstDateTime, humanize } from "@/lib/utils";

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

function verificationVariant(status: string): "success" | "default" | "neutral" {
  if (status === "verified_official") return "success";
  if (status === "corroborated") return "default";
  return "neutral";
}

export default function NewsIntelligencePage() {
  const queryClient = useQueryClient();
  const { notify } = useToast();
  const [instrumentFilter, setInstrumentFilter] = useState<string>("");
  const [impactFilter, setImpactFilter] = useState<string>("");

  const meQuery = useQuery(authMeQuery());
  const isOwner = meQuery.data?.user.role === "owner_admin";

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

  const syncMutation = useMutation({
    mutationFn: quantApiClient.triggerNewsSync,
    onSuccess: async (res) => {
      const failNote =
        res.failed_sources.length > 0
          ? ` (${res.failed_sources.length} source failed)`
          : "";
      notify(
        `News synced: ${res.items_inserted} new, ${res.items_deduplicated} deduplicated from ${res.sources_polled} source(s)${failNote}.`,
        "success",
      );
      await queryClient.invalidateQueries({ queryKey: ["news-feed"] });
    },
    onError: (err) => {
      notify(
        err instanceof ApiClientError ? err.message : "News sync failed.",
        "error",
      );
    },
  });

  const isAuthError =
    newsQuery.isError &&
    newsQuery.error instanceof ApiClientError &&
    newsQuery.error.status === 401;

  const hasFilters = Boolean(instrumentFilter || impactFilter);
  const items = newsQuery.data?.items ?? [];

  const filterControls = (
    <div className="flex flex-wrap items-center gap-3">
      <div className="flex items-center gap-1.5">
        <label htmlFor="news-instrument-filter" className="text-xs text-ink-muted">
          Instrument
        </label>
        <select
          id="news-instrument-filter"
          value={instrumentFilter}
          onChange={(e) => setInstrumentFilter(e.target.value)}
          className="h-8 rounded-md border border-line-strong bg-canvas px-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <option value="">All</option>
          <option value="NIFTY">NIFTY</option>
          <option value="BANKNIFTY">BANKNIFTY</option>
        </select>
      </div>

      <div className="flex items-center gap-1.5">
        <label htmlFor="news-impact-filter" className="text-xs text-ink-muted">
          Impact
        </label>
        <select
          id="news-impact-filter"
          value={impactFilter}
          onChange={(e) => setImpactFilter(e.target.value)}
          className="h-8 rounded-md border border-line-strong bg-canvas px-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <option value="">All</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>
      </div>

      {isOwner ? (
        <Button
          size="sm"
          variant="primary"
          onClick={() => syncMutation.mutate()}
          disabled={syncMutation.isPending}
        >
          {syncMutation.isPending ? "Syncing..." : "Sync news"}
        </Button>
      ) : null}
    </div>
  );

  return (
    <div>
      <PageHeader
        title="News"
        description="Source-verified, deduplicated Indian market and macro catalysts tagged for NIFTY and BANKNIFTY."
        actions={!isAuthError ? filterControls : undefined}
        meta={
          newsQuery.isFetching && !newsQuery.isPending ? (
            <span>Updating</span>
          ) : newsQuery.data ? (
            <span>
              {items.length} {items.length === 1 ? "item" : "items"}
            </span>
          ) : undefined
        }
      />

      <Section title="Feed">
        {newsQuery.isPending ? (
          <div className="divide-y divide-line" aria-label="Loading news feed">
            {Array.from({ length: 5 }).map((_, index) => (
              <div key={index} className="space-y-2 py-4">
                <div className="flex items-center gap-2">
                  <Skeleton className="h-4 w-28" />
                  <Skeleton className="h-4 w-24" />
                </div>
                <Skeleton className="h-5 w-3/4" />
                <Skeleton className="h-4 w-1/2" />
              </div>
            ))}
          </div>
        ) : isAuthError ? (
          <StateMessage
            tone="signin"
            title="Sign in required"
            description="Sign in to inspect deduplicated RBI, SEBI, NSE, and macro news with source provenance. No placeholder headlines are fabricated."
            action={
              <Link
                href="/login"
                className={cn(buttonVariants({ variant: "primary", size: "sm" }))}
              >
                Sign in
              </Link>
            }
          />
        ) : newsQuery.isError ? (
          <StateMessage
            tone="error"
            title="Could not load news feed"
            description={
              newsQuery.error instanceof ApiClientError
                ? newsQuery.error.message
                : "The news endpoint did not respond. Try again in a moment."
            }
            action={
              <Button size="sm" onClick={() => void newsQuery.refetch()}>
                Retry
              </Button>
            }
          />
        ) : items.length === 0 ? (
          <StateMessage
            tone="empty"
            title={hasFilters ? "No matching news items" : "No ingested news items yet"}
            description={
              hasFilters
                ? "No headlines match the selected instrument and impact filters."
                : "Run workers/news-ingestion/main.py with enabled official sources to populate verified announcements."
            }
            action={
              hasFilters ? (
                <Button
                  size="sm"
                  onClick={() => {
                    setInstrumentFilter("");
                    setImpactFilter("");
                  }}
                >
                  Clear filters
                </Button>
              ) : undefined
            }
          />
        ) : (
          <ol className="divide-y divide-line">
            {items.map((item) => (
              <li key={item.id} className="py-4 first:pt-1">
                <article className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-ink">{item.source_name}</span>
                      <Badge variant={tierVariant(item.source_tier)}>
                        {humanize(item.source_tier)}
                      </Badge>
                      <span className="text-ink-muted">·</span>
                      <time
                        dateTime={item.published_ts ?? item.received_ts}
                        className="tabular-nums text-ink-muted"
                      >
                        {formatIstDateTime(item.published_ts ?? item.received_ts)}
                      </time>
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge variant={impactVariant(item.impact_level)}>
                        {humanize(item.impact_level)} impact
                      </Badge>
                      <Badge variant={verificationVariant(item.verification_status)}>
                        {humanize(item.verification_status)}
                      </Badge>
                      {item.instruments.map((inst) => (
                        <Badge key={inst} variant="default">
                          {inst}
                        </Badge>
                      ))}
                    </div>
                  </div>

                  <h3 className="text-[15px] font-medium leading-snug text-ink">
                    <a
                      href={item.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-baseline gap-1.5 hover:text-accent-text hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    >
                      <span>{item.title}</span>
                      <ExternalLink
                        aria-hidden="true"
                        className="h-3.5 w-3.5 shrink-0 translate-y-0.5 text-ink-muted"
                      />
                    </a>
                  </h3>

                  {item.ai_summary ? (
                    <p className="border-l-2 border-line-strong pl-3 text-sm leading-relaxed text-ink-2">
                      <span className="font-medium text-ink">AI summary: </span>
                      {item.ai_summary}
                    </p>
                  ) : null}

                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-muted">
                    <span>Category: {humanize(item.category)}</span>
                    <span className="tabular-nums">
                      Corroborations: {item.corroboration_count}
                    </span>
                    {item.ai_summary ? <span>Verify primary source</span> : null}
                  </div>
                </article>
              </li>
            ))}
          </ol>
        )}
      </Section>
    </div>
  );
}
