"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Sparkles } from "lucide-react";
import { VerdictBadge } from "@/components/agents/verdict-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader, Section } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { Callout, StateMessage } from "@/components/ui/state-message";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { useWorkspace } from "@/components/providers/workspace-provider";
import { agentLabel } from "@/lib/agents";
import { isUnauthorized } from "@/lib/api-errors";
import {
  agentApprovalsQuery,
  agentAssessmentsQuery,
  agentRunsQuery,
  alertEventsQuery,
  feedStatusQuery,
  journalQuery,
  marketOverviewQuery,
  paperPerformanceQuery,
  paperPositionsQuery,
  systemInfoQuery,
} from "@/lib/queries";
import {
  cn,
  formatInr,
  formatIstDateTime,
  formatIstLongDate,
  formatIstTime,
  formatNumber,
  formatSignedPercent,
  humanize,
  toNumber,
} from "@/lib/utils";

function changeTone(value: string | number | null | undefined): string {
  const n = toNumber(value);
  if (n === null || n === 0) return "text-ink-2";
  return n > 0 ? "text-pos" : "text-neg";
}

export default function OverviewPage() {
  const { instrument, openAssistant, requestAgentRun } = useWorkspace();

  const systemQuery = useQuery(systemInfoQuery());
  const feedQuery = useQuery(feedStatusQuery());
  const overviewQuery = useQuery(marketOverviewQuery());
  const assessmentsQuery = useQuery(agentAssessmentsQuery());
  const approvalsQuery = useQuery(agentApprovalsQuery());
  const alertsQuery = useQuery(alertEventsQuery());
  const positionsQuery = useQuery(paperPositionsQuery());
  const perfQuery = useQuery(paperPerformanceQuery());
  const runsQuery = useQuery(agentRunsQuery());
  const journalListQuery = useQuery(journalQuery());

  const overview = overviewQuery.data;
  const feed = feedQuery.data;
  const system = systemQuery.data;

  const latestBriefing = (assessmentsQuery.data?.assessments ?? []).find(
    (a) => a.instrument === instrument,
  ) ?? assessmentsQuery.data?.assessments[0] ?? null;

  const pendingApprovals = (approvalsQuery.data?.approvals ?? []).filter(
    (a) => a.status === "pending_review",
  );
  const openAlerts = (alertsQuery.data?.items ?? []).filter(
    (e) => e.status === "fired" && !e.acknowledged_at,
  );
  const openPositions = (positionsQuery.data?.positions ?? []).filter(
    (p) => p.status === "open",
  );

  const authRequired =
    isUnauthorized(overviewQuery.error) &&
    isUnauthorized(assessmentsQuery.error);

  const tradeDate = overview?.trade_date_ist
    ? formatIstLongDate(overview.trade_date_ist)
    : formatIstLongDate(new Date());
  const sessionLabel = overview?.session_phase
    ? humanize(overview.session_phase)
    : system?.market_session_phase
      ? humanize(system.market_session_phase)
      : "Unchecked";

  return (
    <div className="space-y-2">
      <PageHeader
        title="Market overview"
        description="Daily workspace for NIFTY and BANKNIFTY intraday options intelligence, AI research briefings, and simulated paper positions."
        meta={
          <>
            <span>{tradeDate}</span>
            <StatusIndicator
              tone={sessionLabel.toLowerCase() === "open" ? "pos" : "neutral"}
              label={`Session: ${sessionLabel}`}
            />
            {feed ? (
              <StatusIndicator
                tone={
                  feed.data_quality === "valid"
                    ? "pos"
                    : feed.data_quality === "delayed"
                      ? "warn"
                      : "neutral"
                }
                label={`Feed: ${humanize(feed.feed_status)} (${humanize(feed.data_quality)})`}
              />
            ) : null}
          </>
        }
        actions={
          <>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => requestAgentRun("chief_market_analyst")}
            >
              <Sparkles aria-hidden="true" className="h-3.5 w-3.5 text-accent-text" />
              Analyze {instrument}
            </Button>
            <Link
              href="/market"
              className="inline-flex h-7 items-center gap-1 rounded-md px-2.5 text-[13px] font-medium text-ink-2 hover:bg-hover hover:text-ink"
            >
              Open market
              <ArrowRight aria-hidden="true" className="h-3.5 w-3.5" />
            </Link>
          </>
        }
      />

      {authRequired ? (
        <Callout tone="info" className="mb-4">
          Sign in to load live market intelligence, AI briefings, alerts, and paper positions.{" "}
          <Link href="/login" className="font-medium text-accent-text underline">
            Sign in
          </Link>
        </Callout>
      ) : null}

      {/* Market summary strip */}
      <Section
        id="market-summary"
        title="Market summary"
        description="Verified spot levels and session context. Missing values are shown as dashes, never fabricated."
        action={
          <Link href="/market" className="text-accent-text hover:underline">
            Detailed view
          </Link>
        }
      >
        {overviewQuery.isPending ? (
          <div className="grid gap-4 sm:grid-cols-3">
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
          </div>
        ) : overview ? (
          <div className="grid divide-y divide-line sm:grid-cols-3 sm:divide-x sm:divide-y-0">
            {[
              {
                name: "NIFTY",
                value: overview.nifty.spot_close,
                pct: overview.nifty.day_change_pct,
                state: `OR: ${humanize(overview.nifty.or_15m_state)} · ${humanize(overview.nifty.mtf_consensus)}`,
                quality: overview.nifty.data_quality,
              },
              {
                name: "BANKNIFTY",
                value: overview.banknifty.spot_close,
                pct: overview.banknifty.day_change_pct,
                state: `OR: ${humanize(overview.banknifty.or_15m_state)} · ${humanize(overview.banknifty.mtf_consensus)}`,
                quality: overview.banknifty.data_quality,
              },
              {
                name: "INDIA VIX",
                value: overview.indiavix.spot_close,
                pct: overview.indiavix.day_change_pct,
                state: `Context only · Regime: ${humanize(overview.indiavix.regime)}`,
                quality: overview.indiavix.data_quality,
              },
            ].map((row) => (
              <div key={row.name} className="py-3 first:pt-0 sm:px-4 sm:py-1 sm:first:pl-0">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-ink-2">{row.name}</span>
                  <span className="text-[11px] text-ink-muted">{humanize(row.quality)}</span>
                </div>
                <div className="mt-1 flex items-baseline gap-2 tabular-nums">
                  <span className="text-xl font-semibold text-ink">
                    {formatNumber(row.value)}
                  </span>
                  <span className={cn("text-xs font-medium", changeTone(row.pct))}>
                    {formatSignedPercent(row.pct)}
                  </span>
                </div>
                <p className="mt-1 text-xs text-ink-muted">{row.state}</p>
              </div>
            ))}
          </div>
        ) : isUnauthorized(overviewQuery.error) ? (
          <StateMessage
            tone="signin"
            title="Market summary requires sign-in"
            description="Authenticate to view live NIFTY, BANKNIFTY, and INDIA VIX intelligence."
          />
        ) : (
          <StateMessage
            tone="unavailable"
            title="Market summary unavailable"
            description="No verified market snapshot is currently available from the API."
          />
        )}
      </Section>

      {/* Market briefing */}
      <Section
        id="market-briefing"
        title="Market briefing"
        description="Latest advisory research output. AI-generated analysis is strictly separate from verified market data."
        action={
          <Link href="/agents" className="text-accent-text hover:underline">
            All briefings
          </Link>
        }
      >
        {assessmentsQuery.isPending ? (
          <Skeleton className="h-24 w-full" />
        ) : latestBriefing ? (
          <article className="space-y-3 rounded-md border border-line bg-surface/50 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="default">AI-generated advisory</Badge>
                <span className="text-xs font-medium text-ink">{latestBriefing.instrument}</span>
                <VerdictBadge verdict={latestBriefing.verdict} />
                <span className="text-xs text-ink-2">
                  Confidence: {humanize(latestBriefing.confidence_band)}
                </span>
              </div>
              <span className="text-xs text-ink-muted tabular-nums">
                {formatIstDateTime(latestBriefing.created_at)}
              </span>
            </div>

            <p className="text-sm leading-relaxed text-ink">{latestBriefing.summary}</p>

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-2 text-xs text-ink-2">
              <span>Data quality: {humanize(latestBriefing.data_quality)}</span>
              <Link href="/agents" className="text-accent-text hover:underline">
                Open detailed research
              </Link>
            </div>
          </article>
        ) : isUnauthorized(assessmentsQuery.error) ? (
          <StateMessage
            tone="signin"
            title="Sign in to view AI briefings"
            description="Chief Analyst briefings are available to authenticated workspace members."
          />
        ) : (
          <StateMessage
            tone="empty"
            title="No briefing generated yet"
            description={`Run Chief Market Analyst on ${instrument} to generate an advisory briefing.`}
            action={
              <Button
                size="sm"
                variant="secondary"
                onClick={() => requestAgentRun("chief_market_analyst")}
              >
                Run Chief Market Analyst
              </Button>
            }
          />
        )}
      </Section>

      {/* Needs your attention */}
      <Section
        id="needs-attention"
        title="Needs your attention"
        description="Pending human approvals, unacknowledged alerts, and feed or risk warnings."
      >
        {pendingApprovals.length === 0 &&
        openAlerts.length === 0 &&
        !perfQuery.data?.manual_halt &&
        feed?.data_quality !== "stale" ? (
          <p className="text-sm text-ink-2">Nothing requires immediate action.</p>
        ) : (
          <ul className="divide-y divide-line">
            {perfQuery.data?.manual_halt ? (
              <li className="flex items-center justify-between gap-3 py-2.5">
                <StatusIndicator tone="neg" label="Paper trading manual halt is active" />
                <Link href="/paper" className="text-xs text-accent-text hover:underline">
                  Review risk profile
                </Link>
              </li>
            ) : null}

            {feed && (feed.data_quality === "stale" || feed.feed_status === "disconnected") ? (
              <li className="flex items-center justify-between gap-3 py-2.5">
                <StatusIndicator
                  tone="warn"
                  label={`Market feed is ${humanize(feed.feed_status)} (${humanize(feed.data_quality)})`}
                />
                <Link href="/system/feed" className="text-xs text-accent-text hover:underline">
                  Inspect feed
                </Link>
              </li>
            ) : null}

            {pendingApprovals.slice(0, 5).map((item) => (
              <li key={item.id} className="flex items-center justify-between gap-3 py-2.5">
                <div className="min-w-0">
                  <span className="text-sm font-medium text-ink">
                    Approval: {humanize(item.proposal_type)}
                  </span>
                  <span className="ml-2 text-xs text-ink-muted">
                    {formatIstTime(item.created_at)}
                  </span>
                </div>
                <Button size="sm" variant="secondary" onClick={() => openAssistant("approvals")}>
                  Review
                </Button>
              </li>
            ))}

            {openAlerts.slice(0, 5).map((alert) => (
              <li key={alert.id} className="flex items-center justify-between gap-3 py-2.5">
                <div className="min-w-0">
                  <span className="text-sm text-ink">{alert.title}</span>
                  <span className="ml-2 text-xs text-ink-muted">
                    {humanize(alert.severity)} · {formatIstTime(alert.occurred_at)}
                  </span>
                </div>
                <Link href="/alerts" className="text-xs text-accent-text hover:underline">
                  Open alerts
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Section>

      {/* Paper trading summary */}
      <Section
        id="paper-summary"
        title="Paper trading summary"
        description="Simulated intraday positions only — no live broker orders are placed."
        action={
          <Link href="/paper" className="text-accent-text hover:underline">
            Paper desk
          </Link>
        }
      >
        {positionsQuery.isPending ? (
          <Skeleton className="h-20 w-full" />
        ) : isUnauthorized(positionsQuery.error) ? (
          <StateMessage
            tone="signin"
            title="Sign in to view paper positions"
            description="Simulated positions and realized P&L are private to your account."
          />
        ) : openPositions.length === 0 ? (
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-ink-2">
            <span>
              No open paper positions.
              {perfQuery.data
                ? ` Realized P&L: ${formatInr(perfQuery.data.realized_pnl_inr)} · Capital: ${formatInr(perfQuery.data.allocated_capital_inr)}.`
                : ""}
            </span>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-line text-xs text-ink-muted">
                  <th scope="col" className="py-2 pr-4 font-medium">Contract</th>
                  <th scope="col" className="py-2 pr-4 text-right font-medium">Qty</th>
                  <th scope="col" className="py-2 pr-4 text-right font-medium">Entry</th>
                  <th scope="col" className="py-2 pr-4 text-right font-medium">Stop / Target</th>
                  <th scope="col" className="py-2 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line tabular-nums">
                {openPositions.map((pos) => (
                  <tr key={pos.id} className="hover:bg-hover">
                    <td className="py-2 pr-4 font-medium text-ink">
                      {pos.instrument} {pos.strike_price} {pos.option_type} ({pos.expiry_date})
                    </td>
                    <td className="py-2 pr-4 text-right text-ink-2">{pos.qty}</td>
                    <td className="py-2 pr-4 text-right text-ink">
                      {formatNumber(pos.avg_entry_price)}
                    </td>
                    <td className="py-2 pr-4 text-right text-ink-2">
                      {formatNumber(pos.stop_loss_price)} / {formatNumber(pos.target_price)}
                    </td>
                    <td className="py-2">
                      <Badge variant="warning">{humanize(pos.status)}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      {/* Recent activity */}
      <Section
        id="recent-activity"
        title="Recent activity"
        description="Latest agent runs and trade journal notes."
      >
        {runsQuery.isPending && journalListQuery.isPending ? (
          <Skeleton className="h-16 w-full" />
        ) : (runsQuery.data?.runs.length ?? 0) === 0 &&
          (journalListQuery.data?.entries.length ?? 0) === 0 ? (
          <p className="text-sm text-ink-2">No recent agent runs or journal entries.</p>
        ) : (
          <ul className="divide-y divide-line text-sm">
            {(runsQuery.data?.runs ?? []).slice(0, 4).map((run) => (
              <li key={run.id} className="flex items-center justify-between gap-3 py-2">
                <span className="truncate text-ink">
                  {agentLabel(run.agent_name)}{" "}
                  <span className="text-xs text-ink-2">({humanize(run.status)})</span>
                </span>
                <span className="shrink-0 text-xs text-ink-muted tabular-nums">
                  {formatIstTime(run.started_at)}
                </span>
              </li>
            ))}
            {(journalListQuery.data?.entries ?? []).slice(0, 3).map((entry) => (
              <li key={entry.id} className="flex items-center justify-between gap-3 py-2">
                <Link href="/journal" className="truncate text-ink hover:underline">
                  Journal: {entry.setup_tag} — {entry.rationale}
                </Link>
                <span className="shrink-0 text-xs text-ink-muted tabular-nums">
                  {formatIstTime(entry.created_at)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}
