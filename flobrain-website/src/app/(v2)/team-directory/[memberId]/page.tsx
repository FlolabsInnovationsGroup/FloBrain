import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { getTeamDirectoryMember } from "@/components/v2/member-profile/mockData";
import { TeamDirectoryScreen } from "@/components/v2/member-profile/TeamDirectoryScreen";
import type { MembershipStatus } from "@/components/v2/member-profile/types";

export const metadata: Metadata = {
  title: "Team Directory",
};

export default async function TeamDirectoryMemberPage({
  params,
  searchParams,
}: {
  params: Promise<{ memberId: string }>;
  searchParams: Promise<{
    membership?: string;
    assignWarning?: string;
    inactiveDialog?: string;
    inactiveFailed?: string;
  }>;
}) {
  const { memberId } = await params;
  const member = getTeamDirectoryMember(memberId);
  if (!member) notFound();

  const query = await searchParams;
  const initialMembership: MembershipStatus =
    query.membership === "inactive" ? "inactive" : "active";

  return (
    <TeamDirectoryScreen
      member={member}
      initialMembership={initialMembership}
      initialAssignWarning={query.assignWarning === "1"}
      initialInactiveDialog={query.inactiveDialog === "1"}
      initialInactiveFailed={query.inactiveFailed === "1"}
    />
  );
}
