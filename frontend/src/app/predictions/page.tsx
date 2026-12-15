import type { Metadata } from "next";

import { PredictionView } from "@/components/prediction/prediction-view";
import { PageHeader } from "@/components/ui";

export const metadata: Metadata = { title: "Prediksi Penjualan Album" };

export default function PredictionsPage() {
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Machine learning" title="Prediksi Penjualan Album">
        Estimasi penjualan album fisik pada 7 dan 30 hari pertama setelah rilis, dihitung oleh model
        machine learning dari informasi yang tersedia saat rilis. Hasilnya adalah estimasi
        statistik, bukan angka penjualan aktual.
      </PageHeader>
      <PredictionView />
    </div>
  );
}
