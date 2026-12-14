import type { Metadata } from "next";

import { GroupDetailView } from "@/components/groups/group-detail";

export const metadata: Metadata = { title: "Detail Grup K-pop" };

export default async function GroupPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <GroupDetailView id={id} />;
}
