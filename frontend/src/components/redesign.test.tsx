import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  comparisonItem,
  ids,
  jsonResponse,
  mockFetch,
  page,
  rankingItem,
  rankingResponse,
  summary,
} from "@/test/fixtures";
import type { GroupSummary } from "@/lib/types";

import { AlbumDetailView } from "./albums/album-detail";
import { GroupCard } from "./cards";
import { TopAlbumsTeaser } from "./home/home-sections";

afterEach(() => vi.unstubAllGlobals());

// SYNTHETIC fixtures (shapes only).
const group: GroupSummary = {
  id: ids.c,
  name: "Group One",
  aliases: [],
  generation: "gen4",
  group_category: "girl_group",
  debut_year: 2019,
  country: "KR",
  current_labels: [],
  status: "no_end_recorded",
  provenance: {},
  image_url: null,
  current_member_count: 5,
  spotify_artist_id: null,
  youtube_channel_id: null,
  latest_album_cover_url: "https://coverartarchive.org/release/x/front-500",
};

describe("GroupCard", () => {
  it("uses the group's own latest album artwork as cover", () => {
    render(<GroupCard group={group} />);
    expect(screen.getByAltText("Cover Group One (artwork album terbaru)")).toHaveAttribute(
      "src",
      group.latest_album_cover_url,
    );
    expect(screen.getByRole("link")).toHaveAttribute("href", `/groups/${ids.c}`);
  });

  it("falls back to the placeholder when no artwork exists", () => {
    render(<GroupCard group={{ ...group, latest_album_cover_url: null }} />);
    expect(screen.getByRole("img", { name: /tidak tersedia/ })).toBeInTheDocument();
  });
});

describe("AlbumDetailView", () => {
  it("shows tracklist and keeps YouTube video data pending", async () => {
    const album = {
      ...comparisonItem(ids.a, "Alpha EP", null),
      songs: [
        { id: ids.b, track_number: 1, title: "Intro", duration_ms: 95_000, is_title_track: null },
      ],
      album_videos: [],
    };
    mockFetch(async () => jsonResponse(album));
    render(<AlbumDetailView id={ids.a} />);
    expect(await screen.findByRole("heading", { name: "Alpha EP" })).toBeInTheDocument();
    expect(screen.getByText("Intro")).toBeInTheDocument();
    expect(screen.getByText("1:35")).toBeInTheDocument();
    expect(screen.getByText("Video YouTube belum ditampilkan")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Bandingkan album ini" })).toHaveAttribute(
      "href",
      `/compare?ids=${ids.a}`,
    );
  });

  it("keeps the official title intact and shows the MusicBrainz disambiguation apart", async () => {
    const album = {
      ...comparisonItem(ids.a, "WELCOME BACK", null),
      title_disambiguation: "Japanese version",
      songs: [],
      album_videos: [],
    };
    mockFetch(async () => jsonResponse(album));
    render(<AlbumDetailView id={ids.a} />);
    expect(await screen.findByRole("heading", { name: "WELCOME BACK" })).toBeInTheDocument();
    expect(screen.getByText(/Japanese version · keterangan pembeda/)).toBeInTheDocument();
  });
});

describe("TopAlbumsTeaser", () => {
  it("explains an empty ranking instead of inventing entries", async () => {
    mockFetch(async () => jsonResponse(rankingResponse()));
    render(<TopAlbumsTeaser />);
    expect(await screen.findByText("Belum ada album di ranking bulan ini")).toBeInTheDocument();
    expect(
      screen.getByText("YouTube integration is disabled while the compliance review is pending."),
    ).toBeInTheDocument();
  });

  it("lists real ranking rows when the backend returns them", async () => {
    mockFetch(async () =>
      jsonResponse(
        rankingResponse({
          main_ranking: page([rankingItem(1, summary(ids.a, "Alpha EP"), "COMPLETE", 80, 70)]),
        }),
      ),
    );
    render(<TopAlbumsTeaser />);
    expect(await screen.findByText("Alpha EP")).toBeInTheDocument();
  });
});
