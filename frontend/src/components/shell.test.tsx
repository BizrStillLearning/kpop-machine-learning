import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { jsonResponse, mockFetch } from "@/test/fixtures";

import { SiteHeader } from "./site-header";
import { SystemStatus } from "./system-status";

vi.mock("next/navigation", () => ({ usePathname: () => "/rankings" }));
afterEach(() => vi.unstubAllGlobals());

describe("SiteHeader (responsive navigation)", () => {
  it("marks the active page and hides desktop nav on small screens", () => {
    render(<SiteHeader />);
    const desktop = screen.getByRole("navigation", { name: "Navigasi utama" });
    expect(desktop).toHaveClass("hidden", "md:block");
    expect(screen.getByRole("link", { name: "Top Albums Bulan Ini" })).toHaveAttribute(
      "aria-current",
      "page",
    );
  });

  it("toggles the mobile menu", async () => {
    const user = userEvent.setup();
    render(<SiteHeader />);
    const toggle = screen.getByRole("button", { name: "Buka menu" });
    expect(toggle).toHaveClass("md:hidden");
    expect(screen.queryByRole("navigation", { name: "Navigasi seluler" })).not.toBeInTheDocument();
    await user.click(toggle);
    expect(screen.getByRole("navigation", { name: "Navigasi seluler" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Tutup menu" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });
});

describe("SystemStatus", () => {
  it("shows integration status from /health", async () => {
    mockFetch(() =>
      jsonResponse({
        status: "ok",
        database: { status: "ok" },
        last_successful_ingestion_at: {
          musicbrainz: "2026-12-08T00:00:00Z",
          spotify: null,
          youtube: null,
        },
        integrations: {
          musicbrainz: "CONFIGURED",
          spotify: "NOT_CONFIGURED",
          youtube: "DISABLED_PENDING_COMPLIANCE",
        },
        checked_at: "2026-12-09T00:00:00Z",
      }),
    );
    render(<SystemStatus />);
    expect(await screen.findByText("Dinonaktifkan (compliance pending)")).toBeInTheDocument();
    expect(screen.getByText("Belum ada ingestion")).toBeInTheDocument();
    expect(screen.getByText("Terhubung")).toBeInTheDocument();
  });

  it("shows an error state when the backend is unreachable", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Promise.reject(new TypeError("Failed to fetch"))),
    );
    render(<SystemStatus />);
    expect(await screen.findByText("Backend tidak dapat dihubungi")).toBeInTheDocument();
  });
});
