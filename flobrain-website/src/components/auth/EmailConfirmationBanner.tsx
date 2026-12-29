"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation } from "@tanstack/react-query";
import { MailWarning, X } from "lucide-react";
import { getAccessToken } from "@/contexts/AuthContext";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { api } from "@/lib/api";

/**
 * Reminds a signed-in user whose email is not confirmed yet. Until they enter the
 * emailed code, the backend does not link their Notion tasks, hours and
 * masterclasses, so those screens look empty. Shown only when the profile says
 * `email_verified: false`.
 */
export function EmailConfirmationBanner() {
  const { data: user } = useCurrentUser({
    enabled: typeof window !== "undefined" && Boolean(getAccessToken()),
  });
  const [dismissed, setDismissed] = useState(false);
  const resend = useMutation({ mutationFn: () => api.resendVerificationEmail() });

  if (dismissed || user?.email_verified !== false) return null;

  const sent = resend.data && !resend.data.error;

  return (
    <div className="fb-email-banner" role="region" aria-label="Email confirmation">
      <MailWarning className="fb-email-banner-icon" size={18} aria-hidden="true" />
      <div className="fb-email-banner-body">
        <p className="fb-email-banner-title">Confirm your email to see your Notion work</p>
        <p className="fb-email-banner-text">
          We sent a 6-digit code to <strong>{user.email}</strong>. Your Notion tasks, hours and
          masterclasses appear in FloBrain once you enter it.
        </p>
        {resend.data ? (
          <p className="fb-email-banner-text" role="status">
            {sent ? "A new code is on its way. Check your inbox." : resend.data.error}
          </p>
        ) : null}
      </div>
      <Link href="/verify-email" className="fb-email-banner-action">
        Enter code
      </Link>
      <button
        type="button"
        className="fb-email-banner-action"
        disabled={resend.isPending || sent}
        onClick={() => resend.mutate()}
      >
        {resend.isPending ? "Sending…" : sent ? "Sent" : "Send a new code"}
      </button>
      <button
        type="button"
        className="fb-email-banner-close"
        aria-label="Hide this reminder"
        onClick={() => setDismissed(true)}
      >
        <X size={14} aria-hidden="true" />
      </button>
    </div>
  );
}
