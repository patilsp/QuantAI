import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  ErrorEnvelopeSchema,
  FeedStatusResponseSchema,
  MeResponseSchema,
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

  it("renders Phase 2 Market Intelligence placeholder without fabricated data", () => {
    render(<MarketIntelligencePage />);
    expect(screen.getByText("Market Intelligence")).toBeInTheDocument();
    expect(screen.getByText(/Scheduled — Phase 2/i)).toBeInTheDocument();
  });
});
