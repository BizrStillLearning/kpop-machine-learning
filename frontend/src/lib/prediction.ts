// Presentation helpers for the Stage 4 sales-prediction feature.

import type { Horizon } from "./types";

export const HORIZONS: Horizon[] = ["7d", "30d"];

export const HORIZON_LABEL: Record<Horizon, string> = {
  "7d": "7 hari pertama",
  "30d": "30 hari pertama",
};

/** Human-readable explanation for backend reason codes (unknown codes fall back to the API message). */
export const REASON_LABEL: Record<string, string> = {
  NOT_CONFIGURED: "Belum ada artefak model yang disetujui untuk horizon ini.",
  ML_RUNTIME_MISSING: "Runtime ML (kpop_ml / scikit-learn) belum terpasang di server API.",
  ARTIFACT_NOT_FOUND: "Artefak model yang dikonfigurasi tidak ditemukan.",
  METADATA_INVALID: "Metadata artefak model tidak valid.",
  NOT_TRAINED: "Riset Phase 3 tidak menghasilkan model terlatih (data tidak mencukupi).",
  HORIZON_MISMATCH: "Artefak yang dikonfigurasi milik horizon lain.",
  FEATURE_SCHEMA_MISMATCH: "Skema fitur artefak berbeda dengan versi aplikasi.",
  PROMOTION_GATE_NOT_PASSED: "Model belum mengalahkan kedua baseline pada test set temporal.",
  LIBRARY_VERSION_MISMATCH: "Versi scikit-learn artefak berbeda dengan server.",
  CHECKSUM_MISMATCH: "Checksum artefak tidak cocok dengan metadata.",
  LOAD_FAILED: "Artefak model gagal dimuat.",
  RELEASE_DATE_MISSING: "Album belum memiliki tanggal rilis lengkap.",
  ALBUM_TYPE_MISSING: "Tipe rilis album tidak diketahui.",
  SALES_HISTORY_MISSING:
    "Artis memiliki rilis sebelumnya, tetapi data penjualannya belum tersimpan — model tidak menebak riwayat yang hilang.",
  SALES_HISTORY_CONFLICT: "Data penjualan historis artis saling bertentangan.",
};

export function reasonText(code: string | null, fallback: string | null): string {
  return (code && REASON_LABEL[code]) || fallback || "Alasan tidak diketahui.";
}

export const INPUT_LABEL: Record<string, string> = {
  release_date: "Tanggal rilis",
  album_type: "Tipe album",
  track_count: "Jumlah track",
  artist_type: "Tipe artis",
  artist_debut_date: "Tanggal debut artis",
  prev_log_sales: "Penjualan album sebelumnya",
  artist_mean_log_sales: "Rata-rata penjualan artis",
};

export function inputLabel(name: string): string {
  return INPUT_LABEL[name] ?? name;
}

/** Fraction -> percent text; null stays null (rendered as missing, never 0). */
export function formatPercent(fraction: number | null | undefined): string | null {
  return fraction === null || fraction === undefined ? null : `${(fraction * 100).toFixed(1)}%`;
}

export function formatDecimal(value: number | null | undefined, digits = 3): string | null {
  return value === null || value === undefined ? null : value.toFixed(digits);
}

export function sourceLabel(source: string | null): string | null {
  if (!source) return null;
  return { hanteo: "Hanteo", circle: "Circle Chart" }[source] ?? source;
}
