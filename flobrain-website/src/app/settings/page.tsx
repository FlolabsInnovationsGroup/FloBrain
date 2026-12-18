"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchProfile, settingsKeys } from "@/lib/api/settings";
import { fetchUsageQuota, usageKeys } from "@/lib/api/usage";
import PreferencesSettings from "../profile/components/PreferencesSettings";
import { apiErrorMessage } from "@/lib/api/common";

function Card({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <div className="fb-auth-card rounded-2xl p-6">
      <p className="fb-auth-label text-sm uppercase tracking-wide">{label}</p>
      <h2 className="fb-auth-heading mt-2 truncate text-xl font-semibold">{value}</h2>
      <p className="fb-auth-muted mt-2">{hint}</p>
    </div>
  );
}

export default function SettingsPage() {
  const profile = useQuery({ queryKey: settingsKeys.profile, queryFn: fetchProfile });
  const quota = useQuery({ queryKey: usageKeys.quota, queryFn: fetchUsageQuota });
  const loading = "Loading…";
  const planName = quota.isPending ? loading : quota.isError ? "Unavailable" : (quota.data?.plan_id ?? "No plan yet");

  return (
    <main className="fb-auth-bg w-full min-h-screen px-6 py-10">
      <section className="mx-auto w-full max-w-7xl">
        <div className="mb-10">
          <p className="fb-auth-label text-sm font-medium">Workspace Settings</p>
          <h1 className="fb-auth-heading mt-2 text-3xl font-bold md:text-5xl">Account Settings</h1>
          <p className="fb-auth-muted mt-4 max-w-2xl">
            Manage your FloBrain profile, workspace preferences, and subscription details.
          </p>
        </div>

        {profile.isError ? (
          <p role="alert" className="mb-6 text-sm text-[var(--fb-brain-error)]">
            {apiErrorMessage(profile.error, "Couldn't load your profile.")}
          </p>
        ) : null}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <Card
            label="Name"
            value={profile.isPending ? loading : profile.data?.fullName || "—"}
            hint="Your account display name."
          />
          <Card
            label="Email"
            value={profile.isPending ? loading : profile.data?.email || "—"}
            hint="The email connected to your FloBrain account."
          />
          <Card label="Current Plan" value={planName} hint="Your active FloBrain usage plan." />
        </div>

        <div className="fb-auth-card mt-8 rounded-2xl p-6">
          <h2 className="fb-auth-heading mb-4 text-2xl font-bold">Preferences</h2>
          <PreferencesSettings />
        </div>
      </section>
    </main>
  );
}
