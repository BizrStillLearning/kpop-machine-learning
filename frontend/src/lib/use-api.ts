"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "./api";

export type AsyncState<T> =
  | { status: "idle"; data: null; error: null }
  | { status: "loading"; data: T | null; error: null }
  | { status: "success"; data: T; error: null }
  | { status: "error"; data: null; error: ApiError };

type Settled<T> = { requestKey: string; data?: T; error?: ApiError };

function toApiError(e: unknown): ApiError {
  return e instanceof ApiError ? e : new ApiError(0, "UNKNOWN", "Terjadi kesalahan tak terduga.");
}

/**
 * Runs `fetcher` whenever `key` changes (null key = idle). In-flight requests are aborted on
 * change/unmount so a stale response can never overwrite a newer one. The loading state is
 * derived from the request key, so no state is set synchronously inside the effect.
 */
export function useApi<T>(
  key: string | null,
  fetcher: (signal: AbortSignal) => Promise<T>,
): AsyncState<T> & { reload: () => void } {
  const [settled, setSettled] = useState<Settled<T> | null>(null);
  const [nonce, setNonce] = useState(0);
  const fetcherRef = useRef(fetcher);

  useEffect(() => {
    fetcherRef.current = fetcher;
  });

  const requestKey = key === null ? null : `${key}#${nonce}`;

  useEffect(() => {
    if (requestKey === null) return;
    const controller = new AbortController();
    fetcherRef
      .current(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setSettled({ requestKey, data });
      })
      .catch((e: unknown) => {
        if (!controller.signal.aborted) setSettled({ requestKey, error: toApiError(e) });
      });
    return () => controller.abort();
  }, [requestKey]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);

  let state: AsyncState<T>;
  if (requestKey === null) {
    state = { status: "idle", data: null, error: null };
  } else if (settled?.requestKey === requestKey) {
    state = settled.error
      ? { status: "error", data: null, error: settled.error }
      : { status: "success", data: settled.data as T, error: null };
  } else {
    // Keep showing the previous data while the next request is in flight.
    state = { status: "loading", data: settled?.data ?? null, error: null };
  }
  return { ...state, reload };
}

export function useDebounced<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(id);
  }, [value, delayMs]);
  return debounced;
}
