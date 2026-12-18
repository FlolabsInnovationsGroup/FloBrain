import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { NewDocEditor } from "../new/NewDocEditor";

export const metadata: Metadata = {
  title: "Edit Doc",
};

export default async function EditDocPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^\d{1,12}$/.test(id)) notFound();
  return <NewDocEditor docId={Number(id)} />;
}
