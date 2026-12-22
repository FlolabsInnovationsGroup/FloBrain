import type { Metadata } from "next";
import { MeetingsOverview } from "./components/MeetingsOverview";

export const metadata: Metadata = {
  title: "Meetings",
};

export default function MeetingsPage() {
  return <MeetingsOverview />;
}
