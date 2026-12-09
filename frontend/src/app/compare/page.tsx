import type { Metadata } from "next";
import { Suspense } from "react";

import { CompareView } from "@/components/compare/compare-view";
import { LoadingRows } from "@/components/ui";

export const metadata: Metadata = { title: "Bandingkan Album" };

export default function ComparePage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Bandingkan Album</h1>
        <p className="mt-1 text-sm text-slate-600">
          Pilih 2–4 album. Tautan halaman ini dapat dibagikan dan memuat pilihan yang sama.
        </p>
      </header>
      <Suspense fallback={<LoadingRows rows={3} label="Memuat halaman perbandingan" />}>
        <CompareView />
      </Suspense>
    </div>
  );
}
