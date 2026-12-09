"use client";

import { ErrorState } from "@/components/ui";

export default function GlobalError({ reset }: { error: Error; reset: () => void }) {
  return <ErrorState message="Halaman gagal dimuat." onRetry={reset} />;
}
