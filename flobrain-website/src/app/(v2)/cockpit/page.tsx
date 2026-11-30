import type { Metadata } from "next";
import { CockpitScreen } from "@/components/v2/cockpit/CockpitScreen";
import { cockpitStateFrom } from "@/components/v2/cockpit/cockpitData";

export const metadata: Metadata = { title: "Cockpit | FloBrain" };

/** `?preview=empty` or `?preview=loading` shows the new-member and loading frames. */
export default async function CockpitPage({
  searchParams,
}: {
  searchParams: Promise<{ preview?: string | string[] }>;
}) {
  const { preview } = await searchParams;
  return <CockpitScreen state={cockpitStateFrom(preview)} />;
}
