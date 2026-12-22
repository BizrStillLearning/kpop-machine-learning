import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { MISSING_LABEL } from "@/lib/format";
import { comparisonItem, ids, jsonResponse, mockFetch, page, summary } from "@/test/fixtures";

import { CompareView } from "./compare-view";

const nav = vi.hoisted(() => ({ replace: vi.fn(), search: "" }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace }),
  usePathname: () => "/compare",
  useSearchParams: () => new URLSearchParams(nav.search),
}));

const catalog = [
  summary(ids.a, "Alpha EP"),
  summary(ids.b, "Beta Album"),
  summary(ids.c, "Gamma Single"),
  summary(ids.d, "Delta EP"),
  summary(ids.e, "Epsilon EP"),
];
const titles: Record<string, string> = Object.fromEntries(catalog.map((a) => [a.id, a.title]));

function backend(options: { compareStatus?: number; compareBody?: unknown } = {}) {
  return mockFetch(async (url, init) => {
    if (url.pathname === "/api/v1/albums") {
      const term = (url.searchParams.get("search") ?? "").toLowerCase();
      return jsonResponse(page(catalog.filter((a) => a.title.toLowerCase().includes(term))));
    }
    if (url.pathname === "/api/v1/albums/compare") {
      if (options.compareStatus) return jsonResponse(options.compareBody, options.compareStatus);
      const { album_ids } = JSON.parse(String(init?.body)) as { album_ids: string[] };
      return jsonResponse({
        albums: album_ids.map((id, i) =>
          comparisonItem(id, titles[id] ?? id, i === 1 ? null : 40 + i * 10),
        ),
        generated_at: "2026-12-09T00:00:00Z",
      });
    }
    return jsonResponse({ error: { code: "NOT_FOUND", message: "x", details: null } }, 404);
  });
}

async function search(user: ReturnType<typeof userEvent.setup>, term: string) {
  const input = screen.getByLabelText("Cari album atau artis");
  await user.clear(input);
  await user.type(input, term);
  return screen.findByRole("list", { name: "Hasil pencarian" }, { timeout: 2000 });
}

async function addAlbum(user: ReturnType<typeof userEvent.setup>, title: string) {
  await search(user, title.split(" ")[0] ?? title);
  await user.click(await screen.findByRole("button", { name: `Tambah ${title}` }));
}

beforeEach(() => {
  nav.replace.mockReset();
  nav.search = "";
});
afterEach(() => vi.unstubAllGlobals());

describe("CompareView", () => {
  it("searches the catalog and shows results", async () => {
    const user = userEvent.setup();
    backend();
    render(<CompareView />);
    const list = await search(user, "ep");
    expect(within(list).getByText("Alpha EP")).toBeInTheDocument();
    expect(within(list).getByText("Delta EP")).toBeInTheDocument();
    expect(within(list).queryByText("Beta Album")).not.toBeInTheDocument();
  });

  it("shows an empty state when nothing matches", async () => {
    const user = userEvent.setup();
    backend();
    render(<CompareView />);
    await user.type(screen.getByLabelText("Cari album atau artis"), "zzz");
    expect(
      await screen.findByText("Album tidak ditemukan", {}, { timeout: 2000 }),
    ).toBeInTheDocument();
  });

  it("selects and removes albums, syncing the shareable URL", async () => {
    const user = userEvent.setup();
    backend();
    render(<CompareView />);
    await addAlbum(user, "Alpha EP");
    const selected = screen.getByRole("list", { name: "Album terpilih" });
    expect(within(selected).getByText("Alpha EP")).toBeInTheDocument();
    expect(nav.replace).toHaveBeenLastCalledWith(`/compare?ids=${ids.a}`, { scroll: false });
    expect(screen.getByRole("button", { name: /Bandingkan/ })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Hapus Alpha EP" }));
    expect(screen.queryByRole("list", { name: "Album terpilih" })).not.toBeInTheDocument();
    expect(nav.replace).toHaveBeenLastCalledWith("/compare", { scroll: false });
  });

  it("prevents selecting the same album twice", async () => {
    const user = userEvent.setup();
    backend();
    render(<CompareView />);
    await addAlbum(user, "Alpha EP");
    expect(screen.getByRole("button", { name: "Alpha EP sudah dipilih" })).toBeDisabled();
  });

  it.each([2, 3, 4])("compares %i albums in one view", async (n) => {
    const user = userEvent.setup();
    const fetchMock = backend();
    render(<CompareView />);
    const picks = catalog.slice(0, n);
    for (const album of picks) await addAlbum(user, album.title);
    await user.click(screen.getByRole("button", { name: `Bandingkan ${n} album` }));

    const table = await screen.findByRole("table");
    for (const album of picks)
      expect(within(table).getAllByText(album.title).length).toBeGreaterThan(0);
    const compareCall = fetchMock.mock.calls.find(([u]) => String(u).endsWith("/albums/compare"));
    expect(JSON.parse(String((compareCall?.[1] as RequestInit).body))).toEqual({
      album_ids: picks.map((a) => a.id),
    });
    // second album has no Spotify data: shown explicitly, never as 0
    expect(screen.getAllByText("Data Tidak Tersedia").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Integrasi dinonaktifkan")).toHaveLength(n);
  });

  it("blocks a fifth album", async () => {
    const user = userEvent.setup();
    backend();
    render(<CompareView />);
    for (const album of catalog.slice(0, 4)) await addAlbum(user, album.title);
    await search(user, "Epsilon");
    expect(
      await screen.findByRole("button", { name: "Tambah Epsilon EP" }, { timeout: 2000 }),
    ).toBeDisabled();
    expect(screen.getByText("4/4 dipilih")).toBeInTheDocument();
  });

  it("auto-compares a shared link and ignores invalid ids", async () => {
    nav.search = `ids=${ids.a},not-a-uuid,${ids.b}`;
    backend();
    render(<CompareView />);
    expect(await screen.findByRole("table")).toBeInTheDocument();
    expect(screen.getByText(/1 ID dari tautan diabaikan/)).toBeInTheDocument();
  });

  it("shows a loading skeleton while comparing", async () => {
    nav.search = `ids=${ids.a},${ids.b}`;
    let release: (r: Response) => void = () => {};
    mockFetch(() => new Promise<Response>((resolve) => (release = resolve)));
    render(<CompareView />);
    expect(screen.getByRole("status", { name: "Memuat perbandingan" })).toBeInTheDocument();
    release(
      jsonResponse({
        albums: [comparisonItem(ids.a, "A", 1), comparisonItem(ids.b, "B", 2)],
        generated_at: "2026-12-09T00:00:00Z",
      }),
    );
    expect(await screen.findByRole("table")).toBeInTheDocument();
  });

  it("explains albums that were not found", async () => {
    nav.search = `ids=${ids.a},${ids.e}`;
    backend({
      compareStatus: 404,
      compareBody: {
        error: { code: "NOT_FOUND", message: "missing", details: { missing_album_ids: [ids.e] } },
      },
    });
    render(<CompareView />);
    expect(await screen.findByText("Sebagian album tidak ditemukan")).toBeInTheDocument();
    expect(screen.getByText("Tidak ditemukan")).toBeInTheDocument();
  });

  it("shows backend validation errors", async () => {
    nav.search = `ids=${ids.a},${ids.b}`;
    backend({
      compareStatus: 422,
      compareBody: {
        error: { code: "VALIDATION_ERROR", message: "Request validation failed", details: [] },
      },
    });
    render(<CompareView />);
    expect(await screen.findByText("Request validation failed")).toBeInTheDocument();
  });

  it("shows an error state with retry on API failure", async () => {
    nav.search = `ids=${ids.a},${ids.b}`;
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
        : jsonResponse({
            albums: [comparisonItem(ids.a, "A", 1), comparisonItem(ids.b, "B", 2)],
            generated_at: "2026-12-09T00:00:00Z",
          }),
    );
    render(<CompareView />);
    expect(await screen.findByRole("alert")).toHaveTextContent("An unexpected error occurred");
    fail = false;
    await user.click(screen.getByRole("button", { name: "Coba lagi" }));
    await waitFor(() => expect(screen.getByRole("table")).toBeInTheDocument());
  });

  it("shows total duration only when the backend reports one", async () => {
    nav.search = `ids=${ids.a},${ids.b}`;
    backend({
      compareStatus: 200,
      compareBody: {
        albums: [
          comparisonItem(ids.a, "A", null, { total_duration_ms: 2_400_000 }),
          comparisonItem(ids.b, "B", null, { total_duration_ms: null }),
        ],
        generated_at: "2026-12-09T00:00:00Z",
      },
    });
    render(<CompareView />);
    const row = (await screen.findByRole("rowheader", { name: /Total durasi/ })).closest("tr");
    expect(row).toHaveTextContent("40:00");
    const cells = row?.querySelectorAll("td") ?? [];
    expect(cells[1]).toHaveTextContent(MISSING_LABEL); // unknown, not 0:00
  });

  it("keeps the comparison table horizontally scrollable on small screens", async () => {
    nav.search = `ids=${ids.a},${ids.b}`;
    backend();
    render(<CompareView />);
    await screen.findByRole("table");
    expect(screen.getByTestId("comparison-scroll")).toHaveClass("overflow-x-auto");
  });
});
