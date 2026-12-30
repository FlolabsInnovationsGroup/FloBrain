"use client";

import { Pencil } from "lucide-react";
import { useRouter } from "next/navigation";

import { PROFILE_UPDATED_TOAST } from "./mockData";
import {
  BasicInformationCard,
  InfoCallout,
  LockHint,
  ProfileBreadcrumb,
  ProfileHeader,
  ProfileToast,
  RoleAndTeamsCard,
  SectionHeading,
} from "./primitives";
import type { MemberProfile } from "./types";

import "./member-profile.css";

export function MemberProfileScreen({
  profile,
  showUpdatedToast = false,
}: {
  profile: MemberProfile;
  showUpdatedToast?: boolean;
}) {
  const router = useRouter();
  const titleId = "mp-profile-name";

  return (
    <main className="fb-v2-member-profile" aria-labelledby={titleId}>
      <ProfileBreadcrumb
        items={[{ label: "Settings", href: "/settings" }, { label: "My profile" }]}
      />

      <ProfileHeader
        profile={profile}
        availability={profile.availability}
        membership={profile.membership}
        membershipLabel={profile.membership === "active" ? "Active member" : "Inactive member"}
        titleId={titleId}
        membershipHelper={<LockHint>Set by your team lead or an admin</LockHint>}
        actions={
          <button
            type="button"
            className="mp-btn mp-btn-primary"
            onClick={() => router.push("/my-profile/edit")}
          >
            <Pencil size={13} aria-hidden="true" />
            Edit profile
          </button>
        }
      />

      <div className="mp-grid">
        <section className="mp-section" aria-labelledby="mp-basic-heading">
          <SectionHeading id="mp-basic-heading">Basic information</SectionHeading>
          <BasicInformationCard profile={profile} />
        </section>

        <section className="mp-section" aria-labelledby="mp-role-heading">
          <SectionHeading id="mp-role-heading">Role and teams</SectionHeading>
          <RoleAndTeamsCard profile={profile} />
          <LockHint className="mp-section-footnote">
            Role and teams are set by a team lead or an admin.
          </LockHint>
        </section>
      </div>

      <InfoCallout />

      {showUpdatedToast ? <ProfileToast toast={PROFILE_UPDATED_TOAST} /> : null}
    </main>
  );
}
