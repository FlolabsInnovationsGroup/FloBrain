"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { AuthLogo, AuthShell, AuthSubmit, BackToSignIn, MailSentMark } from "@/components/auth/AuthChrome";
import { AuthTextField, CodeField } from "@/components/auth/AuthFields";
import { saveRecoveryEmail, saveResetToken } from "@/components/auth/activationDraft";
import { isEmail } from "@/components/auth/passwordRules";
import { useResendCooldown } from "@/components/auth/useResendCooldown";
import { api } from "@/lib/api";

const SEND_FAILED = "We couldn't send the code. Please try again in a moment.";

/**
 * Step 1 of password reset: email the 6-digit code, then check it.
 * A correct code gives a short-lived reset token; /reset-password uses it.
 * The backend answers the same for unknown emails, so this screen does too.
 */
export default function ForgotPassword() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [emailError, setEmailError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [codeError, setCodeError] = useState<string | null>(null);
  const cooldown = useResendCooldown(60);

  const send = useMutation({
    mutationFn: (to: string) => api.requestPasswordReset(to),
    onSuccess: (res, to) => {
      if (res.error) {
        setEmailError(res.status === 429 ? res.error : SEND_FAILED);
        return;
      }
      saveRecoveryEmail(to);
      setSentTo(to);
      setCode("");
      setCodeError(null);
      cooldown.start();
    },
    onError: () => setEmailError(SEND_FAILED),
  });

  const verify = useMutation({
    mutationFn: ({ to, value }: { to: string; value: string }) => api.verifyPasswordResetCode(to, value),
    onSuccess: (res) => {
      if (res.error || !res.data?.reset_token) {
        setCodeError(res.error ?? "This code is wrong or has expired.");
        return;
      }
      saveResetToken(res.data.reset_token);
      router.push("/reset-password");
    },
    onError: () => setCodeError("Something went wrong. Please try again."),
  });

  function handleEmailSubmit(event: React.FormEvent) {
    event.preventDefault();
    const next = email.trim();
    if (!isEmail(next)) {
      setEmailError("Please enter a valid email address.");
      return;
    }
    send.mutate(next);
  }

  function handleCodeSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!sentTo) return;
    if (code.length !== 6) {
      setCodeError("Enter the 6-digit code from the email.");
      return;
    }
    verify.mutate({ to: sentTo, value: code });
  }

  if (sentTo) {
    return (
      <AuthShell>
        <div className="fb-auth-sent">
          <AuthLogo centered />
          <MailSentMark />
          <h1 className="fb-auth-title is-center">Check your email</h1>
          <p className="fb-auth-sent-copy">
            If an account uses <strong>{sentTo}</strong>, we&apos;ve sent it a 6-digit code. It works for 10
            minutes.
          </p>
          <form className="fb-auth-form" onSubmit={handleCodeSubmit} noValidate>
            <CodeField
              id="reset-code"
              value={code}
              error={codeError}
              disabled={verify.isPending}
              onChange={(value) => {
                setCode(value);
                setCodeError(null);
              }}
            />
            <AuthSubmit loading={verify.isPending}>Continue</AuthSubmit>
          </form>
          <div className="fb-auth-note">
            <h2>Didn&apos;t receive the email?</h2>
            <p>Check your spam folder or send a new code.</p>
            <button
              type="button"
              className="fb-auth-outline"
              disabled={send.isPending || cooldown.left > 0}
              onClick={() => send.mutate(sentTo)}
            >
              {cooldown.left > 0 ? `Send a new code in ${cooldown.left}s` : "Send a new code"}
            </button>
            {emailError ? (
              <p className="fb-auth-subtitle" role="alert">
                {emailError}
              </p>
            ) : null}
          </div>
          <BackToSignIn />
        </div>
      </AuthShell>
    );
  }

  return (
    <AuthShell>
      <AuthLogo />
      <h1 className="fb-auth-title">Forgot your password?</h1>
      <p className="fb-auth-subtitle">
        No worries. Enter your registered email and we&apos;ll send you a code to reset it.
      </p>
      <form className="fb-auth-form" onSubmit={handleEmailSubmit} noValidate>
        <AuthTextField
          id="email"
          label="Email"
          type="email"
          autoComplete="email"
          placeholder="sarah.chen@company.com"
          value={email}
          error={emailError}
          disabled={send.isPending}
          onChange={(value) => {
            setEmail(value);
            setEmailError(null);
          }}
        />
        <AuthSubmit loading={send.isPending}>Send code</AuthSubmit>
      </form>
      <BackToSignIn />
    </AuthShell>
  );
}
