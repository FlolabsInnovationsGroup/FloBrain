"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { AuthLogo, AuthShell, AuthSubmit, SuccessMark } from "@/components/auth/AuthChrome";
import { PasswordField, PasswordRules, StrengthMeter } from "@/components/auth/AuthFields";
import { clearResetToken, readResetToken } from "@/components/auth/activationDraft";
import { firstPasswordError } from "@/components/auth/passwordRules";
import { api } from "@/lib/api";

const SESSION_EXPIRED = "Your reset session has expired. Ask for a new code.";

/**
 * Step 2 of password reset: set the new password with the token that
 * /forgot-password saved after the emailed code was checked. Every other
 * session of the account is signed out.
 */
export default function ResetPasswordPage() {
  const router = useRouter();
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [expired, setExpired] = useState(false);

  const reset = useMutation({
    mutationFn: ({ token, value }: { token: string; value: string }) => api.confirmPasswordReset(token, value),
    onSuccess: (res) => {
      if (!res.error) {
        clearResetToken();
        setDone(true);
        return;
      }
      if (res.status === 400 && /reset session/i.test(res.error)) {
        clearResetToken();
        setExpired(true);
      }
      setConfirmError(res.error);
    },
    onError: () => setConfirmError("Something went wrong. Please try again."),
  });
  const loading = reset.isPending;

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const ruleError = firstPasswordError(password);
    if (ruleError) {
      setConfirmError(ruleError);
      return;
    }
    if (password !== confirmPassword) {
      setConfirmError("Passwords do not match.");
      return;
    }
    const token = readResetToken();
    if (!token) {
      setExpired(true);
      setConfirmError(SESSION_EXPIRED);
      return;
    }
    setConfirmError(null);
    reset.mutate({ token, value: password });
  }

  if (done) {
    return (
      <AuthShell>
        <div className="fb-auth-success is-reset">
          <AuthLogo centered />
          <SuccessMark />
          <h1 className="fb-auth-title is-center">Your password has been reset</h1>
          <p className="fb-auth-subtitle is-center">
            You can now sign in to your account using your new password.
          </p>
          <button type="button" className="fb-auth-submit w-full" onClick={() => router.push("/signin")}>
            Return to sign in
          </button>
        </div>
      </AuthShell>
    );
  }

  const mismatch = confirmError === "Passwords do not match.";

  return (
    <AuthShell>
      <AuthLogo />
      <h1 className="fb-auth-title">Create a new password</h1>
      <p className="fb-auth-subtitle">Choose a strong password for your account.</p>
      <form className="fb-auth-form" onSubmit={handleSubmit} noValidate>
        <PasswordField
          id="password"
          label="New password"
          autoComplete="new-password"
          value={password}
          disabled={loading}
          onChange={(value) => {
            setPassword(value);
            if (confirmError && confirmError !== "Passwords do not match.") {
              setConfirmError(firstPasswordError(value));
            }
          }}
        />
        {mismatch ? <StrengthMeter password={password} /> : null}
        <PasswordField
          id="confirm-password"
          label="Confirm new password"
          autoComplete="new-password"
          value={confirmPassword}
          disabled={loading}
          invalid={Boolean(confirmError)}
          error={confirmError}
          onChange={(value) => {
            setConfirmPassword(value);
            setConfirmError(null);
          }}
        />
        {mismatch ? null : <StrengthMeter password={password} />}
        <PasswordRules password={password} revealed={Boolean(confirmError) || password.length > 0} />
        <AuthSubmit loading={loading}>Reset password</AuthSubmit>
      </form>
      {expired ? (
        <p className="fb-auth-subtitle">
          <Link href="/forgot-password">Get a new code</Link>
        </p>
      ) : null}
    </AuthShell>
  );
}
