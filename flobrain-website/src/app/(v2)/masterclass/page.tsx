import type { Metadata } from "next";
import { MasterclassOverview } from "./components/MasterclassOverview";

export const metadata: Metadata = {
  title: "Masterclass",
};

export default function MasterclassPage() {
  return <MasterclassOverview />;
}
