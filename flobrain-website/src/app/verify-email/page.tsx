"use client";

import { Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { settingsKeys } from "@/lib/api/settings";
import { AuthLogo, AuthShell, SuccessMark } from "@/components/auth/AuthChrome";
import { api } from "@/lib/api";

const MISSING_TOKEN = "This confirmation link is incomplete. Open the link from the email again.";

/** Landing page for the link in the confirmation email (`/verify-email?token=...`). */
function VerifyEmail() {
  const router = useRouter();
  const token = useSearchParams().get("token") ?? "";
  const queryClient = useQueryClient();
  // Confirming the same link twice is harmless on the backend, but send it once.
  const result = useQuery({
    queryKey: ["verify-email", token],
    queryFn: async () => {
      const res = await api.verifyEmail(token);
      if (!res.error) {
        // Drop the cached "not confirmed" profile so the reminder disappears.
        void queryClient.invalidateQueries({ queryKey: settingsKeys.profile });
        void queryClient.invalidateQueries({ queryKey: ["profile"] });
      }
      return res;
    },
    enabled: Boolean(token),
    retry: false,
    staleTime: Infinity,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });

  const state = !token
    ? "failed"
    : result.isPending
      ? "checking"
      : result.data && !result.data.error
        ? "verified"
        : "failed";
  const message = !token ? MISSING_TOKEN : (result.data?.error ?? null);

  if (state === "checking") {
    return (
      <AuthShell>
        <AuthLogo centered />
        <h1 className="fb-auth-title is-center">Confirming your email…</h1>
      </AuthShell>
    );
  }

  if (state === "verified") {
    return (
      <AuthShell>
        <div className="fb-auth-success">
          <AuthLogo centered />
          <SuccessMark />
          <h1 className="fb-auth-title is-center">Your email is confirmed</h1>
          <p className="fb-auth-subtitle is-center">
            Your Notion tasks, hours and masterclasses will now appear in FloBrain.
          </p>
          <button type="button" className="fb-auth-submit w-full" onClick={() => router.push("/dashboard")}>
            Go to dashboard
          </button>
        </div>
      </AuthShell>
    );
  }

  return (
    <AuthShell>
      <AuthLogo centered />
      <h1 className="fb-auth-title is-center">We couldn&apos;t confirm your email</h1>
      <p className="fb-auth-subtitle is-center" role="alert">
        {message}
      </p>
      <p className="fb-auth-subtitle is-center">
        Sign in and use “Resend confirmation email” in your profile to get a new link.
      </p>
      <button type="button" className="fb-auth-submit w-full" onClick={() => router.push("/signin")}>
        Go to sign in
      </button>
    </AuthShell>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={null}>
      <VerifyEmail />
    </Suspense>
  );
}
