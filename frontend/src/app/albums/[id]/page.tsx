import type { Metadata } from "next";

import { AlbumDetailView } from "@/components/albums/album-detail";

export const metadata: Metadata = { title: "Detail Album" };

export default async function AlbumPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <AlbumDetailView id={id} />;
}
