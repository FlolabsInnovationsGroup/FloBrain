"use client";

import { memo, useState, type FormEvent } from "react";
import { useMutation } from "@tanstack/react-query";
import { CheckCircle2, Loader2, Send } from "lucide-react";
import {
  CONTACT_COMPANY_TYPES,
  CONTACT_LIMITS,
  submitContact,
  validateContact,
  type ContactCompanyType,
  type ContactPayload,
} from "@/lib/api";
import { apiErrorMessage, apiErrorStatus, apiFieldErrors } from "@/lib/api/common";

const inputClassName =
  "fb-contact-input w-full rounded-xl border px-4 py-3 transition-colors focus:border-[var(--fb-brain-btn)]/50 focus:ring-2 focus:ring-[var(--fb-brain-btn)]/30 disabled:cursor-not-allowed disabled:opacity-50";

const EMPTY: ContactPayload = { name: "", email: "", companyType: "", message: "" };
type FieldErrors = Partial<Record<keyof ContactPayload, string>>;

/** The backend reports company_type; the form calls it companyType. */
function serverFieldErrors(error: unknown): FieldErrors {
  const raw = apiFieldErrors(error);
  const out: FieldErrors = {};
  if (raw.name) out.name = raw.name;
  if (raw.email) out.email = raw.email;
  if (raw.company_type ?? raw.companyType) out.companyType = raw.company_type ?? raw.companyType;
  if (raw.message) out.message = raw.message;
  return out;
}

function FieldError({ id, message }: { id: string; message?: string }) {
  if (!message) return null;
  return (
    <p id={id} className="mt-1 text-sm text-[var(--fb-brain-error)]">
      {message}
    </p>
  );
}

export const ContactForm = memo(function ContactForm() {
  const [formData, setFormData] = useState<ContactPayload>(EMPTY);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);

  const send = useMutation({
    mutationFn: () => submitContact(formData),
    onSuccess: () => {
      setFormData(EMPTY);
      setErrors({});
      setSent(true);
    },
    onError: (error) => {
      const fields = serverFieldErrors(error);
      setErrors(fields);
      if (Object.keys(fields).length > 0) setFormError(null);
      else if (apiErrorStatus(error) === 429) setFormError("Too many messages. Please try again later.");
      else setFormError(apiErrorMessage(error, "We couldn't send your message. Please try again."));
    },
  });
  const isSubmitting = send.isPending;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setSent(false);
    setFormError(null);
    const found = validateContact(formData);
    setErrors(found);
    if (Object.keys(found).length === 0) send.mutate();
  };

  function update<K extends keyof ContactPayload>(key: K, value: ContactPayload[K]) {
    setFormData((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => ({ ...prev, [key]: undefined }));
    setSent(false);
  }

  const describedBy = (key: keyof ContactPayload) => (errors[key] ? `contact-${key}-error` : undefined);

  return (
    <div className="fb-contact-form-card rounded-xl border p-5 sm:p-6 md:p-8">
      <h2 className="fb-contact-heading mb-4 text-lg font-bold sm:mb-6 sm:text-xl">Get in Touch</h2>
      <p className="fb-contact-text-muted mb-5 text-sm sm:mb-6">
        Fill out the form below and we&apos;ll respond within 24 hours.
      </p>

      <form onSubmit={handleSubmit} noValidate className="space-y-4 sm:space-y-5 md:space-y-6">
        <div>
          <input
            type="text"
            name="name"
            aria-label="Full Name"
            placeholder="Full Name"
            autoComplete="name"
            maxLength={CONTACT_LIMITS.field}
            value={formData.name}
            onChange={(e) => update("name", e.target.value)}
            required
            disabled={isSubmitting}
            aria-invalid={!!errors.name || undefined}
            aria-describedby={describedBy("name")}
            className={inputClassName}
          />
          <FieldError id="contact-name-error" message={errors.name} />
        </div>
        <div>
          <input
            type="email"
            name="email"
            aria-label="Work Email"
            placeholder="Work Email"
            autoComplete="email"
            maxLength={CONTACT_LIMITS.field}
            value={formData.email}
            onChange={(e) => update("email", e.target.value)}
            required
            disabled={isSubmitting}
            aria-invalid={!!errors.email || undefined}
            aria-describedby={describedBy("email")}
            className={inputClassName}
          />
          <FieldError id="contact-email-error" message={errors.email} />
        </div>
        <div>
          <select
            name="companyType"
            aria-label="Company Type"
            value={formData.companyType}
            onChange={(e) => update("companyType", e.target.value as ContactCompanyType | "")}
            required
            disabled={isSubmitting}
            aria-invalid={!!errors.companyType || undefined}
            aria-describedby={describedBy("companyType")}
            className={inputClassName}
          >
            <option value="" disabled>
              Company Type
            </option>
            {CONTACT_COMPANY_TYPES.map((type) => (
              <option key={type.value} value={type.value}>
                {type.label}
              </option>
            ))}
          </select>
          <FieldError id="contact-companyType-error" message={errors.companyType} />
        </div>
        <div>
          <textarea
            name="message"
            aria-label="Message"
            placeholder="Message"
            rows={6}
            maxLength={CONTACT_LIMITS.message}
            value={formData.message}
            onChange={(e) => update("message", e.target.value)}
            required
            disabled={isSubmitting}
            aria-invalid={!!errors.message || undefined}
            aria-describedby={describedBy("message")}
            className={`${inputClassName} resize-none`}
          />
          <FieldError id="contact-message-error" message={errors.message} />
        </div>

        {formError ? (
          <p role="alert" className="text-sm text-[var(--fb-brain-error)]">
            {formError}
          </p>
        ) : null}
        {sent ? (
          <p role="status" className="flex items-center gap-2 text-sm text-[var(--fb-brain-success)]">
            <CheckCircle2 size={16} aria-hidden="true" />
            Thanks! Your message was sent.
          </p>
        ) : null}

        <button
          type="submit"
          disabled={isSubmitting}
          className="fb-contact-btn flex w-full items-center justify-center gap-2 rounded-xl px-6 py-3.5 font-semibold shadow-lg transition-opacity duration-200 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isSubmitting ? (
            <>
              <Loader2 size={20} className="animate-spin" />
              Sending...
            </>
          ) : (
            <>
              Send Message
              <Send size={20} />
            </>
          )}
        </button>
      </form>

      <p className="fb-contact-text-subtle mt-5 text-center text-xs sm:mt-6">
        By submitting this form, you agree to our Privacy Policy and Terms of Service.
      </p>
    </div>
  );
});
