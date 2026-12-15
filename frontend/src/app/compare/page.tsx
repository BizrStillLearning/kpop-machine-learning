import type { Metadata } from "next";
import { Suspense } from "react";

import { CompareView } from "@/components/compare/compare-view";
import { LoadingRows, PageHeader } from "@/components/ui";

export const metadata: Metadata = { title: "Bandingkan Album" };

export default function ComparePage() {
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Perbandingan" title="Bandingkan Album">
        Pilih 2–4 album dari grup mana pun. Tautan halaman ini dapat dibagikan dan memuat pilihan
        yang sama.
      </PageHeader>
      <Suspense fallback={<LoadingRows rows={3} label="Memuat halaman perbandingan" />}>
        <CompareView />
      </Suspense>
    </div>
  );
}
