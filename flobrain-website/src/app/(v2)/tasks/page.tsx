import type { Metadata } from "next";
import { MyTasksView } from "./MyTasksView";

export const metadata: Metadata = {
  title: "My Tasks",
};

export default function MyTasksPage() {
  return <MyTasksView />;
}
