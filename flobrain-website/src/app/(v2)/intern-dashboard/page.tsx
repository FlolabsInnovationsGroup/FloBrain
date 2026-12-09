import type { Metadata } from "next";
import { InternDashboardScreen } from "@/components/v2/InternDashboardScreen";

export const metadata: Metadata = {
  title: "Intern Dashboard",
};

type InternDashboardPageProps = {
  searchParams: Promise<{ preview?: string }>;
};

/** `?preview=empty` and `?preview=loading` show the other states of the design. */
export default async function InternDashboardPage({ searchParams }: InternDashboardPageProps) {
  const { preview } = await searchParams;
  const state = preview === "empty" || preview === "loading" ? preview : "dashboard";
  return <InternDashboardScreen state={state} />;
}
