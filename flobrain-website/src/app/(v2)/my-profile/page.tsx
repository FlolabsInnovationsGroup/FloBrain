import type { Metadata } from "next";

import { getMyProfileMock, LEAVE_DATE_ERROR } from "@/components/v2/member-profile/mockData";
import { MemberProfileScreen } from "@/components/v2/member-profile/MemberProfileScreen";

export const metadata: Metadata = {
  title: "My Profile",
};

export default async function MyProfilePage({
  searchParams,
}: {
  searchParams: Promise<{
    updated?: string;
    member?: string;
    picker?: string;
    leave?: string;
    leaveError?: string;
    saved?: string;
    failed?: string;
  }>;
}) {
  const params = await searchParams;
  const profile = getMyProfileMock(
    params.saved === "1" || params.member === "leave" ? "leave" : params.member
  );

  return (
    <MemberProfileScreen
      profile={profile}
      showUpdatedToast={params.updated === "1"}
      initialPickerOpen={params.picker === "1"}
      initialLeaveDialog={params.leave === "1" || params.leaveError === "1"}
      initialLeaveErrors={params.leaveError === "1" ? { until: LEAVE_DATE_ERROR } : undefined}
      initialLeaveUntil={params.leaveError === "1" ? "Dec 27, 2026" : undefined}
      initialToast={
        params.saved === "1" ? "leave-saved" : params.failed === "1" ? "availability-failed" : null
      }
    />
  );
}
