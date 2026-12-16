import type { Metadata } from "next";
import { TimerWeeklyView } from "../components/TimerWeeklyView";

export const metadata: Metadata = {
  title: "Time – Weekly",
};

export default function WeeklyTimePage() {
  return <TimerWeeklyView />;
}
