import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import { vi } from "vitest";

import {
  ids,
  jsonResponse,
  mockFetch,
  modelsStatus,
  page,
  predictionResponse,
  summary,
} from "@/test/fixtures";

import { PredictionView } from "./prediction-view";

afterEach(() => vi.unstubAllGlobals());

const album = summary(ids.a, "Alpha EP");

function backend(options: {
  models?: [boolean, boolean];
  modelsStatus?: number;
  predictStatus?: number;
  predictBody?: unknown;
}) {
  return mockFetch(async (url) => {
    if (url.pathname === "/api/v1/models/active") {
      if (options.modelsStatus)
        return jsonResponse(
          { error: { code: "INTERNAL_ERROR", message: "boom", details: null } },
          options.modelsStatus,
        );
      return jsonResponse(modelsStatus(options.models ?? [true, true]));
    }
    if (url.pathname === "/api/v1/albums") return jsonResponse(page([album]));
    if (url.pathname === "/api/v1/predictions/sales") {
      return jsonResponse(
        options.predictBody ??
          predictionResponse(album, [
            {
              horizon: "7d",
              estimated_sales: 52000,
              estimate_range: { lower: 31000, upper: 86000, method: "p10–p90 test method" },
              model_version: "research-test-7d",
              missing_optional_inputs: ["artist_debut_date"],
            },
            {
              horizon: "30d",
              status: "INSUFFICIENT_DATA",
              target_window: { start: "2025-06-01", end: "2025-06-30" },
              reason_code: "SALES_HISTORY_MISSING",
              message: "api message",
              missing_inputs: ["prev_log_sales", "artist_mean_log_sales"],
            },
          ]),
        options.predictStatus ?? 200,
      );
    }
    return jsonResponse({ error: { code: "NOT_FOUND", message: "x", details: null } }, 404);
  });
}

async function chooseAlbum(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText("Cari album atau artis"), "Alpha");
  await user.click(
    await screen.findByRole("button", { name: "Pilih Alpha EP" }, { timeout: 2000 }),
  );
}

const predictButton = () => screen.getByRole("button", { name: /Prediksi 7 & 30 hari/ });

describe("PredictionView", () => {
  it("shows a loading state while the model status loads", () => {
    mockFetch(() => new Promise<Response>(() => {}));
    render(<PredictionView />);
    expect(screen.getByRole("status", { name: "Memuat status model" })).toBeInTheDocument();
    expect(predictButton()).toBeDisabled();
  });

  it("shows an error state with retry when the status request fails", async () => {
    backend({ modelsStatus: 500 });
    render(<PredictionView />);
    expect(await screen.findByText("Status model tidak dapat dimuat")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Coba lagi" })).toBeInTheDocument();
  });

  it("explains that the feature is unavailable and never requests a prediction", async () => {
    const fetchMock = backend({ models: [false, false] });
    const user = userEvent.setup();
    render(<PredictionView />);
    expect(await screen.findByText("Prediksi penjualan belum tersedia")).toBeInTheDocument();
    expect(
      screen.getAllByText("Belum ada artefak model yang disetujui untuk horizon ini."),
    ).toHaveLength(2);
    expect(screen.getByText("Prediksi tidak dapat dijalankan")).toBeInTheDocument();
    await chooseAlbum(user);
    expect(predictButton()).toBeDisabled();
    const calls = fetchMock.mock.calls.map(([u]) => String(u));
    expect(calls.some((u) => u.includes("/predictions/sales"))).toBe(false);
  });

  it("shows model quality information when models are available", async () => {
    backend({});
    render(<PredictionView />);
    expect(await screen.findAllByText("research-test-7d")).not.toHaveLength(0);
    expect(screen.getAllByText("25.0%")).toHaveLength(2); // MdAPE
    expect(screen.getAllByText("0.432")).toHaveLength(2); // RMSLE
    expect(screen.getByText("Belum ada album dipilih")).toBeInTheDocument();
    expect(predictButton()).toBeDisabled();
  });

  it("selects an album, requests both horizons and renders results with disclaimers", async () => {
    const fetchMock = backend({});
    const user = userEvent.setup();
    render(<PredictionView />);
    await screen.findAllByText("research-test-7d");
    await chooseAlbum(user);

    expect(screen.getByText("Tanggal rilis (T0)")).toBeInTheDocument();
    expect(screen.getByText("EP / Mini Album")).toBeInTheDocument();
    expect(screen.getByText("Siap memprediksi")).toBeInTheDocument();

    await user.click(predictButton());
    const result = await screen.findByLabelText("Hasil prediksi");

    const post = fetchMock.mock.calls.find(([u]) => String(u).includes("/predictions/sales"));
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({
      album_id: ids.a,
      horizons: ["7d", "30d"],
    });
    expect(within(result).getByText(/52\.000/)).toBeInTheDocument();
    expect(within(result).getByText(/31\.000 – 86\.000/)).toBeInTheDocument();
    expect(within(result).getByText("research-test-7d")).toBeInTheDocument();
    expect(within(result).getByText(/Tanggal debut artis/)).toBeInTheDocument();
    // explicit insufficient-data state for 30d, no number shown
    expect(within(result).getByText("Data tidak cukup")).toBeInTheDocument();
    expect(within(result).getByText(/data penjualannya belum tersimpan/)).toBeInTheDocument();
    expect(
      within(result).getByText(/Penjualan album sebelumnya, Rata-rata penjualan artis/),
    ).toBeInTheDocument();
    expect(
      within(result).getByText("Ini estimasi model, bukan angka penjualan aktual"),
    ).toBeInTheDocument();
    expect(within(result).getByText(/Dihitung pada/)).toBeInTheDocument();
  });

  it("handles a model-unavailable response", async () => {
    backend({
      predictStatus: 503,
      predictBody: {
        error: { code: "MODEL_UNAVAILABLE", message: "No model.", details: null },
      },
    });
    const user = userEvent.setup();
    render(<PredictionView />);
    await screen.findAllByText("research-test-7d");
    await chooseAlbum(user);
    await user.click(predictButton());
    expect(await screen.findByText("Model tidak tersedia")).toBeInTheDocument();
  });

  it("handles a prediction failure with retry", async () => {
    backend({
      predictStatus: 500,
      predictBody: {
        error: {
          code: "PREDICTION_FAILED",
          message: "The model could not produce a prediction.",
          details: null,
        },
      },
    });
    const user = userEvent.setup();
    render(<PredictionView />);
    await screen.findAllByText("research-test-7d");
    await chooseAlbum(user);
    await user.click(predictButton());
    expect(await screen.findByText("Prediksi gagal dijalankan")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Coba lagi" })).toBeInTheDocument();
  });

  it("uses responsive grids for model and result cards", async () => {
    backend({});
    render(<PredictionView />);
    const card = (await screen.findByText("Model 7 hari pertama")).closest("section");
    expect(card?.parentElement).toHaveClass("grid", "md:grid-cols-2");
  });
});
