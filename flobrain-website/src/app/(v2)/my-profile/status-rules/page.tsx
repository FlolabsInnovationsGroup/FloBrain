import type { Metadata } from "next";

import { StatusRulesScreen } from "@/components/v2/member-profile/StatusRulesScreen";

export const metadata: Metadata = {
  title: "Status rules",
};

export default function StatusRulesPage() {
  return <StatusRulesScreen />;
}
