import type { Metadata } from "next";

import { MY_PROFILE_DATA } from "@/components/v2/member-profile/mockData";
import { MemberProfileScreen } from "@/components/v2/member-profile/MemberProfileScreen";

export const metadata: Metadata = {
  title: "My Profile",
};

export default async function MyProfilePage({
  searchParams,
}: {
  searchParams: Promise<{ updated?: string }>;
}) {
  const { updated } = await searchParams;
  return <MemberProfileScreen profile={MY_PROFILE_DATA} showUpdatedToast={updated === "1"} />;
}
