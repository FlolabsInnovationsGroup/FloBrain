import type { Metadata } from "next";
import { TimerGoalsView } from "../components/TimerGoalsView";

export const metadata: Metadata = {
  title: "Time – Goals",
};

export default function Page() {
  return <TimerGoalsView />;
}
