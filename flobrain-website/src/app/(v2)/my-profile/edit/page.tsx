import type { Metadata } from "next";

import { EditProfileScreen } from "@/components/v2/member-profile/EditProfileScreen";
import { MY_PROFILE_DATA } from "@/components/v2/member-profile/mockData";

export const metadata: Metadata = {
  title: "Edit Profile",
};

export default function MyProfileEditPage() {
  return <EditProfileScreen profile={MY_PROFILE_DATA} />;
}
