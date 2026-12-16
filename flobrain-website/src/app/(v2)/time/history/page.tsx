import type { Metadata } from "next";
import { TimerHistoryView } from "../components/TimerHistoryView";

export const metadata: Metadata = {
  title: "Time – History",
};

export default function Page() {
  return <TimerHistoryView />;
}
