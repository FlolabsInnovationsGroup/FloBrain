"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { settingsKeys } from "@/lib/api/settings";
import { AuthLogo, AuthShell, AuthSubmit, SuccessMark } from "@/components/auth/AuthChrome";
import { CodeField } from "@/components/auth/AuthFields";
import { useResendCooldown, waitFromMessage } from "@/components/auth/useResendCooldown";
import { getAccessToken } from "@/contexts/AuthContext";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { api } from "@/lib/api";

function VerifiedScreen() {
  const router = useRouter();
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

function useDropCachedProfile() {
  const queryClient = useQueryClient();
  // Drop the cached "not confirmed" profile so the reminder disappears.
  return () => {
    void queryClient.invalidateQueries({ queryKey: settingsKeys.profile });
    void queryClient.invalidateQueries({ queryKey: ["profile"] });
  };
}

/** `/verify-email`: the signed-in user enters the 6-digit code from the email. */
function EnterCode() {
  const signedIn = typeof window !== "undefined" && Boolean(getAccessToken());
  const { data: user } = useCurrentUser({ enabled: signedIn });
  const dropCachedProfile = useDropCachedProfile();
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const cooldown = useResendCooldown(60);

  const confirm = useMutation({
    mutationFn: (value: string) => api.verifyEmailCode(value),
    onSuccess: (res) => {
      if (res.error) {
        setError(res.error);
        return;
      }
      dropCachedProfile();
    },
    onError: () => setError("Something went wrong. Please try again."),
  });

  const resend = useMutation({
    mutationFn: () => api.resendVerificationEmail(),
    onSuccess: (res) => {
      if (!res.error) {
        setNotice("A new code is on its way. Check your inbox.");
        setCode("");
        cooldown.start();
        return;
      }
      const wait = waitFromMessage(res.error);
      if (wait) cooldown.start(wait);
      setNotice(res.error);
    },
  });

  if ((confirm.data && !confirm.data.error) || user?.email_verified === true) {
    return <VerifiedScreen />;
  }

  if (!signedIn) {
    return (
      <AuthShell>
        <AuthLogo centered />
        <h1 className="fb-auth-title is-center">Sign in to confirm your email</h1>
        <p className="fb-auth-subtitle is-center">
          Sign in first, then enter the 6-digit code we emailed you.
        </p>
        <p className="fb-auth-subtitle is-center">
          <Link href="/signin">Go to sign in</Link>
        </p>
      </AuthShell>
    );
  }

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (code.length !== 6) {
      setError("Enter the 6-digit code from the email.");
      return;
    }
    confirm.mutate(code);
  }

  return (
    <AuthShell>
      <AuthLogo />
      <h1 className="fb-auth-title">Confirm your email</h1>
      <p className="fb-auth-subtitle">
        We sent a 6-digit code to {user?.email ? <strong>{user.email}</strong> : "your email"}. It works for 10
        minutes. Confirming connects your Notion tasks, hours and masterclasses to FloBrain.
      </p>
      <form className="fb-auth-form" onSubmit={handleSubmit} noValidate>
        <CodeField
          id="email-code"
          value={code}
          error={error}
          disabled={confirm.isPending}
          onChange={(value) => {
            setCode(value);
            setError(null);
          }}
        />
        <AuthSubmit loading={confirm.isPending}>Confirm email</AuthSubmit>
      </form>
      <div className="fb-auth-resend">
        <button
          type="button"
          className="fb-auth-outline"
          disabled={resend.isPending || cooldown.left > 0}
          onClick={() => resend.mutate()}
        >
          {cooldown.left > 0 ? `Send a new code in ${cooldown.left}s` : "Send a new code"}
        </button>
        {notice ? (
          <p className="fb-auth-subtitle" role="status">
            {notice}
          </p>
        ) : null}
      </div>
      <p className="fb-auth-subtitle">
        <Link href="/dashboard">Do this later</Link>
      </p>
    </AuthShell>
  );
}

/** `/verify-email?token=...`: the link sent by earlier versions of the confirmation email. */
function ConfirmLink({ token }: { token: string }) {
  const router = useRouter();
  const dropCachedProfile = useDropCachedProfile();
  // Confirming the same link twice is harmless on the backend, but send it once.
  const result = useQuery({
    queryKey: ["verify-email", token],
    queryFn: async () => {
      const res = await api.verifyEmail(token);
      if (!res.error) dropCachedProfile();
      return res;
    },
    retry: false,
    staleTime: Infinity,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });

  const state = result.isPending ? "checking" : result.data && !result.data.error ? "verified" : "failed";
  const message = result.data?.error ?? null;

  if (state === "checking") {
    return (
      <AuthShell>
        <AuthLogo centered />
        <h1 className="fb-auth-title is-center">Confirming your email…</h1>
      </AuthShell>
    );
  }

  if (state === "verified") return <VerifiedScreen />;

  return (
    <AuthShell>
      <AuthLogo centered />
      <h1 className="fb-auth-title is-center">We couldn&apos;t confirm your email</h1>
      <p className="fb-auth-subtitle is-center" role="alert">
        {message}
      </p>
      <p className="fb-auth-subtitle is-center">
        Sign in and enter the 6-digit code from the newest email, or send yourself a new one.
      </p>
      <button type="button" className="fb-auth-submit w-full" onClick={() => router.push("/verify-email")}>
        Enter a code
      </button>
    </AuthShell>
  );
}

function VerifyEmail() {
  const token = useSearchParams().get("token") ?? "";
  return token ? <ConfirmLink token={token} /> : <EnterCode />;
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={null}>
      <VerifyEmail />
    </Suspense>
  );
}
