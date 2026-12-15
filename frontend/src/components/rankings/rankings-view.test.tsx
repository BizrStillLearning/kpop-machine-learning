import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { MonthlyRankingResponse } from "@/lib/types";
import {
  ids,
  jsonResponse,
  mockFetch,
  page,
  rankingItem,
  rankingResponse,
  summary,
} from "@/test/fixtures";

import { RankingsView } from "./rankings-view";

afterEach(() => vi.unstubAllGlobals());

const run: MonthlyRankingResponse["ranking_run"] = {
  id: "run-1",
  period_month: "2026-11",
  ranking_status: "finalized",
  ranking_definition: "engagement_based",
  weights_used: { spotify: 0.5, youtube: 0.5 },
  normalization_method: "percentile_rank",
  missing_data_policy: "complete_data_default",
  config_version: "s2v1|tie=average|min=1|sp=latest|yt=on",
  total_albums_evaluated: 3,
  calculated_at: "2026-12-01T01:00:00Z",
};

const ready = {
  youtube_integration: "ENABLED" as const,
  ranking_engine: "READY" as const,
  pending_decisions: [],
  notes: [],
};

function withRanking(partialRequested: boolean): MonthlyRankingResponse {
  return rankingResponse({
    period_month: "2026-11",
    ranking_run: run,
    availability: ready,
    main_ranking: page([
      rankingItem(1, summary(ids.a, "Alpha EP"), "COMPLETE", 50, 100),
      rankingItem(2, summary(ids.b, "Beta Album"), "COMPLETE", 100, 0),
    ]),
    partial_ranking: partialRequested
      ? page([rankingItem(1, summary(ids.c, "Gamma Single"), "PARTIAL_SCORE", 100, null)])
      : null,
  });
}

describe("RankingsView", () => {
  it("explains the YouTube limitation and shows no fake ranking when none exists", async () => {
    mockFetch(() => jsonResponse(rankingResponse()));
    render(<RankingsView initialMonth="2026-12" />);
    expect(await screen.findByText("Keterbatasan data saat ini")).toBeInTheDocument();
    expect(screen.getByText(/compliance review is pending/)).toBeInTheDocument();
    expect(screen.getByText("RANKING_TIE_METHOD (tie handling)")).toBeInTheDocument();
    expect(screen.getByText(/Belum ada ranking untuk/)).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Main Ranking" })).not.toBeInTheDocument();
  });

  it("explains an empty main ranking when YouTube is disabled", async () => {
    mockFetch(() =>
      jsonResponse(
        rankingResponse({
          ranking_run: { ...run!, period_month: "2026-12", ranking_status: "mtd" },
        }),
      ),
    );
    render(<RankingsView initialMonth="2026-12" />);
    expect(await screen.findByText("Main Ranking kosong")).toBeInTheDocument();
    expect(
      screen.getByText(/Complete Data Default karena data YouTube belum tersedia/),
    ).toBeInTheDocument();
  });

  it("fetches and displays the main ranking with metadata and methodology", async () => {
    const fetchMock = mockFetch(() => jsonResponse(withRanking(false)));
    render(<RankingsView initialMonth="2026-11" />);
    const list = await screen.findByRole("list", { name: "Main Ranking" });
    const rows = within(list).getAllByRole("listitem");
    expect(rows).toHaveLength(2);
    expect(within(rows[0]!).getByText("Alpha EP")).toBeInTheDocument();
    expect(within(rows[0]!).getByText("COMPLETE")).toBeInTheDocument();
    expect(within(rows[0]!).getByText("Sumber: Spotify + YouTube")).toBeInTheDocument();
    const meta = screen.getByLabelText("Metadata ranking");
    expect(within(meta).getByText("Finalized")).toBeInTheDocument();
    expect(within(meta).getByText("3")).toBeInTheDocument();
    expect(screen.getByText("Spotify 50% · YouTube 50%")).toBeInTheDocument();
    expect(screen.getByText(/Not Physical Sales/)).toBeInTheDocument();
    expect(screen.queryByText("Keterbatasan data saat ini")).not.toBeInTheDocument();
    const url = new URL(String(fetchMock.mock.calls[0]?.[0]));
    expect(url.searchParams.get("month")).toBe("2026-11");
    expect(url.searchParams.get("include_partial")).toBe("false");
  });

  it("shows the partial ranking separately with PARTIAL SCORE labels", async () => {
    const user = userEvent.setup();
    const fetchMock = mockFetch((url) =>
      jsonResponse(withRanking(url.searchParams.get("include_partial") === "true")),
    );
    render(<RankingsView initialMonth="2026-11" />);
    await screen.findByRole("list", { name: "Main Ranking" });
    await user.click(screen.getByRole("tab", { name: /Partial Ranking/ }));
    const list = await screen.findByRole("list", { name: "Partial Ranking" });
    expect(within(list).getByText("Gamma Single")).toBeInTheDocument();
    expect(within(list).getByText("PARTIAL SCORE")).toBeInTheDocument();
    expect(within(list).getByText("Sumber: Spotify")).toBeInTheDocument();
    expect(within(list).queryByText("Alpha EP")).not.toBeInTheDocument();
    // the YouTube percentile is missing: rendered explicitly, not as 0
    expect(within(list).getByText("Data Tidak Tersedia")).toBeInTheDocument();
    const last = new URL(String(fetchMock.mock.calls.at(-1)?.[0]));
    expect(last.searchParams.get("include_partial")).toBe("true");
  });

  it("passes the status filter to the API", async () => {
    const user = userEvent.setup();
    const fetchMock = mockFetch(() => jsonResponse(withRanking(false)));
    render(<RankingsView initialMonth="2026-11" />);
    await screen.findByRole("list", { name: "Main Ranking" });
    await user.selectOptions(screen.getByLabelText("Status ranking"), "mtd");
    await waitFor(() =>
      expect(new URL(String(fetchMock.mock.calls.at(-1)?.[0])).searchParams.get("status")).toBe(
        "mtd",
      ),
    );
  });

  it("shows real readiness counts and the specific reasons a ranking is missing", async () => {
    const user = userEvent.setup();
    const readiness = {
      albums_total: 1706,
      albums_spotify_linked: 741,
      albums_with_valid_spotify: 0,
      albums_with_youtube_metrics: 0,
      albums_with_both_sources: 0,
      albums_with_one_source: 0,
      albums_with_primary_video: 0,
      ranking_runs_total: 1,
      latest_available_period: "2026-11",
      spotify_configured: true,
      last_spotify_snapshot_at: null,
      scheduler_job_enabled: false,
      blocking_reasons: [
        "RANKING_DECISIONS_PENDING",
        "SCHEDULER_JOB_DISABLED",
        "NOT_CALCULATED",
      ] as const,
    };
    const fetchMock = mockFetch(() => {
      const base = rankingResponse();
      return jsonResponse({
        ...base,
        availability: {
          ...base.availability,
          data_readiness: { ...readiness, blocking_reasons: [...readiness.blocking_reasons] },
        },
      });
    });
    render(<RankingsView initialMonth="2026-12" />);
    expect(await screen.findByText(/Kesiapan data/)).toBeInTheDocument();
    expect(screen.getByText("1.706")).toBeInTheDocument();
    expect(
      screen.getByText(/Job monthly_ranking tidak ada di SCHEDULER_ENABLED_JOBS/),
    ).toBeInTheDocument();
    expect(screen.getByText(/Ranking belum pernah dihitung/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Lihat ranking terakhir/ }));
    await waitFor(() =>
      expect(new URL(String(fetchMock.mock.calls.at(-1)?.[0])).searchParams.get("month")).toBe(
        "2026-11",
      ),
    );
  });

  it("shows loading then error state with retry", async () => {
    const user = userEvent.setup();
    let fail = true;
    mockFetch(() =>
      fail
        ? jsonResponse(
            {
              error: {
                code: "INTERNAL_ERROR",
                message: "An unexpected error occurred",
                details: null,
              },
            },
            500,
          )
        : jsonResponse(withRanking(false)),
    );
    render(<RankingsView initialMonth="2026-11" />);
    expect(screen.getByRole("status", { name: "Memuat ranking" })).toBeInTheDocument();
    expect(await screen.findByRole("alert")).toHaveTextContent("An unexpected error occurred");
    fail = false;
    await user.click(screen.getByRole("button", { name: "Coba lagi" }));
    expect(await screen.findByRole("list", { name: "Main Ranking" })).toBeInTheDocument();
  });
});
