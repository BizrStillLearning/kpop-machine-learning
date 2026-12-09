import Link from "next/link";

import { EmptyState } from "@/components/ui";

export default function NotFound() {
  return (
    <EmptyState title="Halaman tidak ditemukan">
      <Link href="/" className="text-brand-700 underline">
        Kembali ke beranda
      </Link>
    </EmptyState>
  );
}
