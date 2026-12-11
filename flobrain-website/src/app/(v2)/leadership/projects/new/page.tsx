import type { Metadata } from "next";
import { CreateProjectScreen } from "@/components/v2/leadership/projects/CreateProjectScreen";

export const metadata: Metadata = {
  title: "Create Project",
};

export default function CreateProjectPage() {
  return <CreateProjectScreen />;
}
