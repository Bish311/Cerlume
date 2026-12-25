import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AnalyticsSummary } from "../../api/types";
import { AnalyticsPage } from "./analytics-page";

const SUMMARY: AnalyticsSummary = {
  searches_per_day: [
    { day: "2026-12-10", count: 4 },
    { day: "2026-12-11", count: 2 },
  ],
  zero_result_rate: 0.25,
  latency_p50_ms: 25,
  latency_p95_ms: 38,
  cost_per_day: [{ day: "2026-12-10", task: "enrich", cost_microusd: 700 }],
  top_zero_result_queries: [{ query_text: "bish1 teak bench", count: 3 }],
};

vi.mock("../../lib/supabase", async () => {
  const { ADMIN_SESSION, fakeSupabase } =
    await import("../../test/fake-supabase");
  return { getSupabase: () => fakeSupabase(ADMIN_SESSION) };
});

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

function renderPage() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <AnalyticsPage />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.stubEnv("VITE_API_BASE_URL", "http://localhost:8000");
});

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("AnalyticsPage", () => {
  it("shows headline numbers, tables and bars", async () => {
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(jsonResponse(SUMMARY));
    vi.stubGlobal("fetch", fetchMock);
    renderPage();
    expect(await screen.findByText("25%")).toBeTruthy();
    expect(screen.getByText("38 ms")).toBeTruthy();
    expect(screen.getByText("bish1 teak bench")).toBeTruthy();
    expect(screen.getByText("$0.0007")).toBeTruthy();
    expect(screen.getAllByRole("meter")).toHaveLength(3);
    const spend = screen.getByRole("meter", { name: "enrich spend on Dec 10, 2026" });
    expect(spend.getAttribute("aria-valuetext")).toBe("$0.0007");
    const init = fetchMock.mock.calls[0]?.[1];
    expect(new Headers(init?.headers).get("Authorization")).toBe(
      "Bearer jwt-admin",
    );
  });

  it("puts the zero-result table in a named region with column headers", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(SUMMARY)));
    renderPage();
    const region = await screen.findByRole("region", { name: "Searches with no results" });
    const headers = within(region).getAllByRole("columnheader");
    expect(headers.map((header) => header.getAttribute("scope"))).toEqual(["col", "col"]);
  });

  it("shows each figure beside its label without boxes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(SUMMARY)));
    renderPage();
    const value = await screen.findByText("38 ms");
    const label = screen.getByText("Latency p95");
    expect(value.tagName).toBe("DD");
    expect(label.tagName).toBe("DT");
    expect(value.parentElement).toBe(label.parentElement);
    const list = value.closest("dl");
    expect(list?.children).toHaveLength(3);
    expect(list?.querySelector('[class*="border"]')).toBeNull();
    expect(value.className).toBe("text-2xl font-bold tabular-nums");
    expect(label.className).toBe("text-sm text-muted");
  });

  it("puts the spend table in a named region with column headers", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(SUMMARY)));
    renderPage();
    const region = await screen.findByRole("region", { name: "LLM spend per day" });
    const headers = within(region).getAllByRole("columnheader");
    expect(headers.map((header) => header.getAttribute("scope"))).toEqual(["col", "col", "col", "col"]);
    expect(within(region).getByRole("cell", { name: "Dec 10, 2026" }).className).toContain("whitespace-nowrap");
  });

  it("shows the empty state when nothing was logged", async () => {
    const empty: AnalyticsSummary = {
      ...SUMMARY,
      searches_per_day: [],
      cost_per_day: [],
      top_zero_result_queries: [],
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(empty)));
    renderPage();
    expect(await screen.findByText("No searches logged yet")).toBeTruthy();
  });

  it("shows dashes and section messages when only the spend log is empty", async () => {
    const quiet: AnalyticsSummary = {
      ...SUMMARY,
      searches_per_day: [],
      zero_result_rate: 0,
      latency_p50_ms: 0,
      latency_p95_ms: 0,
      top_zero_result_queries: [],
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(quiet)));
    renderPage();
    expect(await screen.findAllByText("–")).toHaveLength(3);
    expect(screen.getByText("No searches in this window")).toBeTruthy();
  });

  it("shows a spend message when no model calls were logged", async () => {
    const free: AnalyticsSummary = { ...SUMMARY, cost_per_day: [] };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(free)));
    renderPage();
    expect(
      await screen.findByText("No model spend in this window"),
    ).toBeTruthy();
  });

  it("shows the error state", async () => {
    const body = {
      error: "unauthorized",
      message: "missing bearer token",
      trace_id: "t-1",
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(body, 401)));
    renderPage();
    expect((await screen.findByRole("alert")).textContent).toContain(
      "missing bearer token",
    );
  });
});
