import type { Metadata } from "next";
import { InternDashboardScreen } from "@/components/v2/InternDashboardScreen";

export const metadata: Metadata = {
  title: "Intern Dashboard",
};

export default function InternDashboardPage() {
  return <InternDashboardScreen />;
}