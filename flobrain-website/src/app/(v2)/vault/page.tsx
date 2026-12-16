import type { Metadata } from "next";
import { VaultScreen, type VaultPreview } from "@/components/v2/vault/VaultScreen";

export const metadata: Metadata = {
  title: "FloVault",
};

const PREVIEWS: readonly VaultPreview[] = ["loading", "error", "empty"];

export default async function VaultPage({
  searchParams,
}: {
  searchParams: Promise<{ preview?: string | string[] }>;
}) {
  const { preview } = await searchParams;
  const state = PREVIEWS.find((value) => value === preview) ?? null;

  return <VaultScreen preview={state} />;
}
