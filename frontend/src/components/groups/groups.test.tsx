import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ids, jsonResponse, mockFetch, page } from "@/test/fixtures";
import type { GroupDetail, GroupSummary, GroupYouTubeResponse } from "@/lib/types";

import { GroupDetailView } from "./group-detail";
import { GroupsDirectory } from "./groups-directory";

afterEach(() => vi.unstubAllGlobals());

// SYNTHETIC fixtures (shapes only).
function group(id: string, name: string, extra: Partial<GroupSummary> = {}): GroupSummary {
  return {
    id,
    name,
    aliases: [],
    generation: "gen4",
    group_category: "girl_group",
    debut_year: 2019,
    country: "KR",
    agency_name: "Test Label",
    status: "active",
    image_url: null,
    current_member_count: 5,
    spotify_artist_id: null,
    youtube_channel_id: null,
    ...extra,
  };
}

const notes = { generation_note: "Generation is an industry convention.", source_note: "MB" };

describe("GroupsDirectory", () => {
  it("sends generation and category filters to the backend", async () => {
    const fetchMock = mockFetch(async () =>
      jsonResponse({ ...page([group(ids.a, "Test Group")]), ...notes }),
    );
    render(<GroupsDirectory />);
    expect(await screen.findByText("Test Group")).toBeInTheDocument();
    expect(screen.getByText("Gen 4")).toBeInTheDocument();

    await userEvent.selectOptions(screen.getByLabelText("Generasi"), "gen5");
    await userEvent.selectOptions(screen.getByLabelText("Tipe grup"), "boy_group");
    const last = new URL(String(fetchMock.mock.calls.at(-1)?.[0]));
    expect(last.pathname).toBe("/api/v1/groups");
    expect(last.searchParams.get("generation")).toBe("gen5");
    expect(last.searchParams.get("group_category")).toBe("boy_group");
  });

  it("labels an unknown group type instead of guessing", async () => {
    mockFetch(async () =>
      jsonResponse({ ...page([group(ids.a, "Test Group", { group_category: null })]), ...notes }),
    );
    render(<GroupsDirectory />);
    expect(await screen.findByText("Tipe belum terverifikasi")).toBeInTheDocument();
  });
});

describe("GroupDetailView", () => {
  const detail: GroupDetail = {
    ...group(ids.a, "Test Group", { spotify_artist_id: "TestSpotifyId000000001" }),
    disambiguation: "South Korean girl group",
    debut_date: "2019-01-20",
    members: [
      {
        artist_id: ids.b,
        name: "Member One",
        musicbrainz_id: null,
        begin: "2019-01",
        end: null,
        membership_status: "current",
        attributes: [],
      },
      {
        artist_id: ids.c,
        name: "Member Two",
        musicbrainz_id: null,
        begin: "2019-01",
        end: "2021-05",
        membership_status: "former",
        attributes: [],
      },
    ],
    album_count: 0,
    spotify: {
      artist_id: "TestSpotifyId000000001",
      url: "https://open.spotify.com/artist/TestSpotifyId000000001",
      image_url: null,
      synced_at: null,
    },
    youtube: null,
    sources: {
      catalog: "musicbrainz",
      musicbrainz_url: "https://musicbrainz.org/artist/x",
      official_url: null,
      catalog_synced_at: "2026-12-14T12:00:00Z",
    },
    updated_at: "2026-12-14T12:00:00Z",
    ...notes,
  };
  const youtube: GroupYouTubeResponse = {
    status: "DISABLED_PENDING_COMPLIANCE",
    channel: null,
    channel_title: null,
    videos: [],
    videos_note: "",
    fetched_at: null,
    cached_until: null,
    disclaimer: "",
    attribution: "",
  };

  it("renders members, Spotify link and the PENDING YouTube state", async () => {
    mockFetch(async (url) => {
      if (url.pathname.endsWith("/youtube")) return jsonResponse(youtube);
      if (url.pathname === "/api/v1/albums") {
        expect(url.searchParams.get("artist_id")).toBe(ids.a);
        return jsonResponse(page([]));
      }
      return jsonResponse(detail);
    });
    render(<GroupDetailView id={ids.a} />);
    expect(await screen.findByRole("heading", { name: "Test Group" })).toBeInTheDocument();
    expect(screen.getByText("Member One")).toBeInTheDocument();
    expect(screen.getByText("Mantan member")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Buka di Spotify" })).toHaveAttribute(
      "href",
      detail.spotify?.url,
    );
    expect(await screen.findByText(/masih PENDING/)).toBeInTheDocument();
    expect(await screen.findByText("Belum ada album")).toBeInTheDocument();
  });

  it("shows a not-found state for unknown groups", async () => {
    mockFetch(async () =>
      jsonResponse(
        { error: { code: "NOT_FOUND", message: "group x not found", details: null } },
        404,
      ),
    );
    render(<GroupDetailView id={ids.e} />);
    expect(await screen.findByText("Grup tidak ditemukan")).toBeInTheDocument();
  });
});
