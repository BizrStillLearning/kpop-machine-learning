"use client";

import { useState } from "react";

function cx(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(" ");
}

const DIMS = {
  sm: "h-12 w-12",
  md: "h-16 w-16",
  lg: "h-28 w-28 sm:h-32 sm:w-32",
  fill: "aspect-square w-full",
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
          "flex shrink-0 items-center justify-center rounded-lg bg-slate-100 text-center text-[10px] leading-tight text-slate-400",
        )}
      >
        No cover
      </div>
    );
  }
  const isLoaded = loaded === src;
  return (
    <div className={cx(dims, "relative shrink-0 overflow-hidden rounded-lg bg-slate-100")}>
      {isLoaded ? null : (
        <div aria-hidden className="absolute inset-0 animate-pulse bg-slate-200" />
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
