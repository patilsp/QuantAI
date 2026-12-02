import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  AlertRuleSummarySchema,
  ErrorEnvelopeSchema,
  FeedStatusResponseSchema,
  MarketAssessmentViewSchema,
  MarketOverviewResponseSchema,
  MeResponseSchema,
  NewsItemListResponseSchema,
  OptionChainResponseSchema,
  PaperPerformanceResponseSchema,
  StrategyListResponseSchema,
  SystemInfoResponseSchema,
} from "@quant-ai/api-contracts";
import LoginPage from "@/app/login/page";
import MarketIntelligencePage from "@/app/market/page";
import { formatInr } from "@/lib/utils";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  usePathname: () => "/login",
}));

describe("Quant AI Phase 1 Frontend", () => {
  it("formats INR capital cleanly", () => {
    expect(formatInr(100000)).toContain("1,00,000");
    expect(formatInr("not-a-number")).toBe("—");
  });

  it("validates canonical SystemInfoResponse contract", () => {
    const parsed = SystemInfoResponseSchema.parse({
      app_name: "Quant AI",
      version: "0.1.0",
      environment: "test",
      timezone: "Asia/Kolkata",
      server_time_utc: "2026-12-01T05:00:00Z",
      server_time_ist: "2026-12-01T10:30:00+05:30",
      market_session_phase: "open",
      initial_capital_inr: "100000.00",
      allowed_instruments: ["NIFTY", "BANKNIFTY"],
      governance: {
        live_trading_enabled: false,
        order_placement_available: false,
        public_registration_enabled: false,
        execution_mode: "manual_only",
        allowed_side: "BUY",
        allowed_product_type: "INTRADAY",
        broker: "DhanHQ API v2 (read-only planned)",
      },
    });
    expect(parsed.governance.live_trading_enabled).toBe(false);
    expect(parsed.allowed_instruments).toEqual(["NIFTY", "BANKNIFTY"]);
  });

  it("validates canonical MeResponse and ErrorEnvelope contracts", () => {
    const me = MeResponseSchema.parse({
      user: {
        id: "01938184-1234-7000-8000-000000000001",
        email: "owner@quant.in",
        display_name: "Owner",
        role: "owner_admin",
        status: "active",
        created_at: "2026-12-01T05:00:00Z",
      },
      profile: {
        initial_capital_inr: "100000.00",
        timezone: "Asia/Kolkata",
        updated_at: "2026-12-01T05:00:00Z",
      },
      session_expires_at: "2026-12-01T17:00:00Z",
    });
    expect(me.user.role).toBe("owner_admin");

    const parsed = ErrorEnvelopeSchema.parse({
      error: {
        code: "NOT_FOUND",
        message: "Resource not found.",
        details: {},
        request_id: "req-1",
        occurred_at: "2026-12-01T05:00:00Z",
      },
    });
    expect(parsed.error.code).toBe("NOT_FOUND");

    const feed = FeedStatusResponseSchema.parse({
      feed_status: "connected",
      data_quality: "valid",
      session_phase: "open",
      clock_skew_ms: 120,
      reconnect_count: 0,
      last_event_utc: "2026-12-01T05:00:00Z",
      dhan_token_configured: true,
      dhan_token_expires_at_utc: "2026-12-02T05:00:00Z",
      dhan_token_expired: false,
    });
    expect(feed.data_quality).toBe("valid");
  });

  it("renders Private Login page with zero public signup links", () => {
    const queryClient = new QueryClient();
    render(
      <QueryClientProvider client={queryClient}>
        <LoginPage />
      </QueryClientProvider>,
    );
    expect(screen.getByText("Private Access Sign-In")).toBeInTheDocument();
    expect(screen.getByText(/Public registration is disabled/i)).toBeInTheDocument();
    expect(screen.queryByText(/Sign up/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Create account/i)).not.toBeInTheDocument();
  });

  it("validates MarketOverviewResponseSchema and renders /market cleanly", () => {
    const overview = MarketOverviewResponseSchema.parse({
      trade_date_ist: "2026-12-02",
      data_quality: "valid",
      session_phase: "open",
      nifty: {
        instrument: "NIFTY",
        trade_date_ist: "2026-12-02",
        data_quality: "valid",
        session_phase: "open",
        spot_close: "24599.0000",
        session_vwap: null,
        vwap_reason: "volume_unavailable",
        or_15m_state: "above",
        mtf_consensus: "aligned_bullish",
        mtf_timeframes: [{ timeframe: "5m", direction: "bullish" }],
        recent_swings: [],
        computed_at_utc: "2026-12-02T05:30:00Z",
      },
      banknifty: {
        instrument: "BANKNIFTY",
        trade_date_ist: "2026-12-02",
        data_quality: "valid",
        session_phase: "open",
        or_15m_state: "unknown",
        mtf_consensus: "insufficient_data",
        mtf_timeframes: [],
        recent_swings: [],
        computed_at_utc: "2026-12-02T05:30:00Z",
      },
      indiavix: {
        instrument: "INDIAVIX",
        context_only: true,
        data_quality: "valid",
        session_phase: "open",
        spot_close: "14.0000",
        regime: "normal",
        computed_at_utc: "2026-12-02T05:30:00Z",
      },
      computed_at_utc: "2026-12-02T05:30:00Z",
    });
    expect(overview.nifty.session_vwap).toBeNull();
    expect(overview.indiavix.context_only).toBe(true);

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={queryClient}>
        <MarketIntelligencePage />
      </QueryClientProvider>,
    );
    expect(
      screen.getByText(/Loading NIFTY, BANKNIFTY, and INDIAVIX intelligence/i),
    ).toBeInTheDocument();

    const newsList = NewsItemListResponseSchema.parse({
      items: [
        {
          id: "01938184-1234-7000-8000-000000000010",
          source_id: "01938184-1234-7000-8000-000000000011",
          source_name: "RBI Press Releases",
          source_tier: "official",
          title: "RBI MPC keeps Repo Rate unchanged",
          source_url: "https://www.rbi.org.in/press/mpc",
          published_ts: "2026-12-02T04:30:00Z",
          received_ts: "2026-12-02T04:31:00Z",
          instruments: ["NIFTY", "BANKNIFTY"],
          category: "macro",
          impact_level: "high",
          verification_status: "verified_official",
          corroboration_count: 1,
          ai_summary: null,
          ai_model: null,
        },
      ],
      next_cursor: null,
    });
    expect(newsList.items[0]?.verification_status).toBe("verified_official");

    const alertRule = AlertRuleSummarySchema.parse({
      id: "01938184-1234-7000-8000-000000000020",
      name: "NIFTY > 24500",
      rule_type: "price",
      instrument: "NIFTY",
      condition_json: { operator: "above", threshold: "24500" },
      severity: "high",
      channels: ["in_app", "telegram"],
      cooldown_seconds: 300,
      enabled: true,
      created_at: "2026-12-02T05:00:00Z",
    });
    expect(alertRule.cooldown_seconds).toBe(300);

    const agentAssessment = MarketAssessmentViewSchema.parse({
      id: "01938184-1234-7000-8000-000000000030",
      agent_run_id: "01938184-1234-7000-8000-000000000031",
      instrument: "NIFTY",
      verdict: "insufficient_data",
      confidence_band: "none",
      summary: "Awaiting live Phase 7 option chain snapshots.",
      evidence_json: { available: false },
      data_quality: "unavailable",
      created_at: "2026-12-02T05:00:00Z",
    });
    expect(agentAssessment.verdict).toBe("insufficient_data");

    const optionChain = OptionChainResponseSchema.parse({
      underlying: "NIFTY",
      expiry_date: "2026-12-10",
      spot_price: "24505.0000",
      snapshot_exchange_ts: "2026-12-02T05:30:00Z",
      received_ts: "2026-12-02T05:30:01Z",
      atm_strike: "24500.0000",
      atm_straddle_price: "243.0000",
      implied_move_pct: "0.9916",
      pcr_oi: "1.0968",
      pcr_volume: "0.9375",
      max_pain_strike: "24500.0000",
      call_oi_wall: "24500.0000",
      put_oi_wall: "24500.0000",
      data_quality: "valid",
      expiry_risk: {
        is_expiry_day: false,
        days_to_expiry: 8,
        is_past_square_off_cutoff: false,
        gamma_risk_elevated: false,
        note: "8 day(s) to expiry.",
      },
      quotes: [],
    });
    expect(optionChain.atm_strike).toBe("24500.0000");

    const strategies = StrategyListResponseSchema.parse({
      strategies: [
        {
          name: "vwap_momentum_buy",
          version: "1.0.0",
          description: "Intraday CE/PE option buying on VWAP momentum.",
          allowed_instruments: ["NIFTY", "BANKNIFTY"],
          default_params: { lookback_bars: 3, qty: 75 },
        },
      ],
    });
    expect(strategies.strategies[0]?.name).toBe("vwap_momentum_buy");

    const perf = PaperPerformanceResponseSchema.parse({
      allocated_capital_inr: "100000.00",
      currently_deployed_inr: "9000.00",
      capital_utilization_pct: "9.00",
      open_positions: 1,
      closed_trades: 0,
      realized_pnl_inr: "0.00",
      total_costs_inr: "0.00",
      win_rate_pct: null,
      expectancy_inr: null,
      manual_halt: false,
    });
    expect(perf.allocated_capital_inr).toBe("100000.00");
  });
});
