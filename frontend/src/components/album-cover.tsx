"use client";

import { useState } from "react";

function cx(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(" ");
}

const DIMS = {
  sm: "h-12 w-12 rounded-lg",
  md: "h-16 w-16 rounded-xl",
  lg: "h-28 w-28 rounded-2xl sm:h-32 sm:w-32",
  xl: "aspect-square w-full max-w-sm rounded-3xl shadow-lift",
  fill: "aspect-square w-full rounded-2xl",
} as const;

/** Only absolute https URLs are rendered; anything else falls back to the placeholder. */
export function isRenderableImageUrl(src: string | null | undefined): src is string {
  if (!src) return false;
  try {
    return new URL(src).protocol === "https:";
  } catch {
    return false;
  }
}

/**
 * Album/artist artwork with a loading skeleton and an explicit fallback. A broken image shows
 * the "no cover" placeholder — never another album's artwork.
 */
export function AlbumCover({
  src,
  title,
  size = "md",
}: {
  src: string | null;
  title: string;
  size?: keyof typeof DIMS;
}) {
  const [loaded, setLoaded] = useState<string | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const dims = DIMS[size];

  if (!isRenderableImageUrl(src) || failed === src) {
    return (
      <div
        role="img"
        aria-label={`Cover ${title} tidak tersedia`}
        className={cx(
          dims,
          "flex shrink-0 items-center justify-center bg-gradient-to-br from-brand-100 to-accent-50 text-center text-xs leading-tight text-brand-700",
        )}
      >
        No cover
      </div>
    );
  }
  const isLoaded = loaded === src;
  return (
    <div className={cx(dims, "relative shrink-0 overflow-hidden bg-brand-50")}>
      {isLoaded ? null : (
        <div aria-hidden className="absolute inset-0 animate-pulse bg-brand-100" />
      )}
      {/* External covers (Cover Art Archive / Spotify CDN): plain <img> avoids proxying them. */}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        ref={(img) => {
          // Cached images can finish before hydration attaches onLoad.
          if (img?.complete && img.naturalWidth > 0 && loaded !== src) setLoaded(src);
        }}
        src={src}
        alt={`Cover ${title}`}
        loading="lazy"
        onLoad={() => setLoaded(src)}
        onError={() => setFailed(src)}
        className={cx(
          "h-full w-full object-cover transition-opacity",
          isLoaded ? "opacity-100" : "opacity-0",
        )}
      />
    </div>
  );
}
