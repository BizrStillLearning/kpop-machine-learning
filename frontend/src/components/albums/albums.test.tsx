import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ids, jsonResponse, mockFetch, page, summary } from "@/test/fixtures";

import { AlbumCover } from "../album-cover";
import { AlbumsCatalog } from "./albums-catalog";

afterEach(() => vi.unstubAllGlobals());

// SYNTHETIC fixtures (shapes only).
const alpha = {
  ...summary(ids.a, "Alpha EP"),
  artist: { id: ids.c, name: "Group One", artist_type: "group" },
  cover_image_url: "https://coverartarchive.org/release/x/front-500",
  musicbrainz_url: "https://musicbrainz.org/release-group/x",
};
const beta = {
  ...summary(ids.b, "Beta Album"),
  artist: { id: ids.d, name: "Group Two", artist_type: "group" },
  cover_image_url: null,
};

describe("AlbumsCatalog", () => {
  it("lists albums from several groups and sends every filter to the backend", async () => {
    const fetchMock = mockFetch(async () => jsonResponse(page([alpha, beta])));
    render(<AlbumsCatalog />);
    expect(await screen.findByText("Alpha EP")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Group One" })).toHaveAttribute(
      "href",
      `/groups/${ids.c}`,
    );
    expect(screen.getByText("Group Two")).toBeInTheDocument();

    await userEvent.selectOptions(screen.getByLabelText("Tipe rilisan"), "ep");
    await userEvent.selectOptions(screen.getByLabelText("Tahun rilis"), "2024");
    await userEvent.type(screen.getByLabelText("Grup / artis"), "two");
    await userEvent.type(screen.getByLabelText("Cari album"), "beta");
    await vi.waitFor(() => {
      const url = new URL(String(fetchMock.mock.calls.at(-1)?.[0]));
      expect(url.searchParams.get("release_type")).toBe("ep");
      expect(url.searchParams.get("release_year")).toBe("2024");
      expect(url.searchParams.get("artist")).toBe("two");
      expect(url.searchParams.get("search")).toBe("beta");
      expect(url.searchParams.get("artist_id")).toBeNull();
    });
  });

  it("scopes to one group from the URL and can clear that scope", async () => {
    const fetchMock = mockFetch(async () => jsonResponse(page([alpha])));
    render(<AlbumsCatalog initialArtistId={ids.c} initialArtistName="Group One" />);
    await screen.findByText("Alpha EP");
    const first = new URL(String(fetchMock.mock.calls.at(0)?.[0]));
    expect(first.searchParams.get("artist_id")).toBe(ids.c);
    await userEvent.click(screen.getByRole("button", { name: "Tampilkan semua grup" }));
    await vi.waitFor(() => {
      const url = new URL(String(fetchMock.mock.calls.at(-1)?.[0]));
      expect(url.searchParams.get("artist_id")).toBeNull();
    });
  });
});

describe("AlbumCover", () => {
  it("shows the image and falls back (never to another cover) when it fails", () => {
    render(<AlbumCover src="https://coverartarchive.org/release/x/front-500" title="Alpha EP" />);
    const img = screen.getByAltText("Cover Alpha EP");
    fireEvent.error(img);
    expect(screen.getByRole("img", { name: "Cover Alpha EP tidak tersedia" })).toBeInTheDocument();
    expect(screen.queryByAltText("Cover Alpha EP")).toBeNull();
  });

  it("rejects missing or non-https URLs", () => {
    const { rerender } = render(<AlbumCover src={null} title="A" />);
    expect(screen.getByRole("img", { name: "Cover A tidak tersedia" })).toBeInTheDocument();
    rerender(<AlbumCover src="javascript:alert(1)" title="A" />);
    expect(screen.getByRole("img", { name: "Cover A tidak tersedia" })).toBeInTheDocument();
  });
});
