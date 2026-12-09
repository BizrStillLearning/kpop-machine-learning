import type { Metadata } from "next";

import { PredictionView } from "@/components/prediction/prediction-view";

export const metadata: Metadata = { title: "Prediksi Penjualan Album" };

export default function PredictionsPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Prediksi Penjualan Album
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-600">
          Estimasi penjualan album fisik pada 7 dan 30 hari pertama setelah rilis, dihitung oleh
          model machine learning dari informasi yang tersedia saat rilis. Hasilnya adalah estimasi
          statistik, bukan angka penjualan aktual.
        </p>
      </header>
      <PredictionView />
    </div>
  );
}
