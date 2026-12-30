"use client";

import { ImageUp, Lock } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";

import { cn } from "@/lib/utils";

import {
  PROFILE_BIO_MAX_LENGTH,
  PROFILE_PHOTO_MAX_BYTES,
  PROFILE_SAVE_ERROR_MESSAGE,
  getProfileFormValues,
  validateProfileForm,
} from "./mockData";
import {
  AlertBanner,
  ProfileAvatar,
  ProfileBreadcrumb,
  ProfileHeader,
  LockHint,
  SectionHeading,
} from "./primitives";
import type { MemberProfile, ProfileFormErrors, ProfileFormValues } from "./types";

import "./member-profile.css";

type BannerState = "none" | "validation" | "save";

const PHOTO_TYPES = ["image/jpeg", "image/png"];

function fieldErrorId(field: keyof ProfileFormValues): string {
  return `mp-${field}-error`;
}

export function EditProfileScreen({ profile }: { profile: MemberProfile }) {
  const router = useRouter();
  const titleId = "mp-edit-profile-name";
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [values, setValues] = useState<ProfileFormValues>(() => getProfileFormValues(profile));
  const [errors, setErrors] = useState<ProfileFormErrors>({});
  const [banner, setBanner] = useState<BannerState>("none");
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [photoError, setPhotoError] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      if (photoUrl && typeof URL.revokeObjectURL === "function") {
        URL.revokeObjectURL(photoUrl);
      }
    };
  }, [photoUrl]);

  const errorCount = Object.keys(errors).length;
  const showValidationBanner = banner === "validation" && errorCount > 0;

  function updateField<K extends keyof ProfileFormValues>(field: K, value: ProfileFormValues[K]) {
    const nextValues = { ...values, [field]: value };
    setValues(nextValues);

    if (banner === "validation") {
      const nextErrors = validateProfileForm(nextValues);
      setErrors(nextErrors);
      if (Object.keys(nextErrors).length === 0) setBanner("none");
      return;
    }

    if (errors[field]) {
      setErrors((current) => {
        if (!current[field]) return current;
        const next = { ...current };
        delete next[field];
        return next;
      });
    }
  }

  function goToSavedProfile() {
    router.push("/my-profile?updated=1");
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors = validateProfileForm(values);

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      setBanner("validation");
      return;
    }

    setErrors({});

    if (banner !== "save") {
      // Simulate a transient save failure so the retry state can be reviewed.
      setBanner("save");
      return;
    }

    goToSavedProfile();
  }

  function handleRetry() {
    const nextErrors = validateProfileForm(values);
    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      setBanner("validation");
      return;
    }
    goToSavedProfile();
  }

  function handleCancel() {
    router.push("/my-profile");
  }

  function handlePhotoButtonClick() {
    fileInputRef.current?.click();
  }

  function handlePhotoChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;

    setPhotoError(null);

    if (!PHOTO_TYPES.includes(file.type)) {
      setPhotoError("Choose a JPG or PNG image.");
      return;
    }

    if (file.size > PROFILE_PHOTO_MAX_BYTES) {
      setPhotoError("Photo must be 5 MB or smaller.");
      return;
    }

    if (typeof URL.createObjectURL === "function") {
      setPhotoUrl(URL.createObjectURL(file));
    }
  }

  function handleRemovePhoto() {
    setPhotoUrl(null);
    setPhotoError(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  return (
    <main className="fb-v2-member-profile" aria-labelledby={titleId}>
      <ProfileBreadcrumb
        items={[
          { label: "Settings", href: "/settings" },
          { label: "My profile", href: "/my-profile" },
          { label: "Edit" },
        ]}
      />

      {showValidationBanner ? (
        <AlertBanner>
          Check the {errorCount} {errorCount === 1 ? "field" : "fields"} marked below. Your changes
          haven&apos;t been saved yet.
        </AlertBanner>
      ) : null}

      {banner === "save" ? (
        <AlertBanner
          action={
            <button type="button" className="mp-btn mp-btn-banner" onClick={handleRetry}>
              Try again
            </button>
          }
        >
          {PROFILE_SAVE_ERROR_MESSAGE}
        </AlertBanner>
      ) : null}

      <ProfileHeader
        profile={profile}
        availability={profile.availability}
        membership={profile.membership}
        membershipLabel={profile.membership === "active" ? "Active member" : "Inactive member"}
        titleId={titleId}
        avatarSrc={photoUrl}
        membershipHelper={<LockHint>Set by your team lead or an admin</LockHint>}
        actions={
          <>
            <button type="button" className="mp-btn mp-btn-ghost" onClick={handleCancel}>
              Cancel
            </button>
            <button type="submit" form="mp-edit-form" className="mp-btn mp-btn-primary">
              Save changes
            </button>
          </>
        }
      />

      <form id="mp-edit-form" className="mp-edit-form" onSubmit={handleSubmit} noValidate>
        <div className="mp-grid">
          <section className="mp-section" aria-labelledby="mp-edit-basic-heading">
            <SectionHeading id="mp-edit-basic-heading">Edit basic information</SectionHeading>
            <div className="mp-card mp-edit-card">
              <div className="mp-photo-field">
                <span className="mp-field-label" id="mp-profile-photo-label">
                  Profile photo
                </span>
                <div className="mp-photo-row">
                  <ProfileAvatar
                    initials={profile.initials}
                    src={photoUrl}
                    alt={photoUrl ? `${profile.fullName} profile photo preview` : undefined}
                    size="sm"
                  />
                  <div className="mp-photo-controls">
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept="image/jpeg,image/png"
                      className="mp-file-input"
                      tabIndex={-1}
                      aria-label="Upload new profile photo"
                      onChange={handlePhotoChange}
                    />
                    <button
                      type="button"
                      className="mp-btn mp-btn-ghost mp-btn-upload"
                      onClick={handlePhotoButtonClick}
                    >
                      <ImageUp size={14} aria-hidden="true" />
                      Upload new photo
                    </button>
                    <button
                      type="button"
                      className="mp-btn mp-btn-ghost"
                      onClick={handleRemovePhoto}
                    >
                      Remove
                    </button>
                    <span className="mp-photo-helper">JPG or PNG, up to 5 MB</span>
                  </div>
                </div>
                {photoError ? (
                  <p className="mp-field-error" role="alert">
                    {photoError}
                  </p>
                ) : null}
              </div>

              <div className="mp-field">
                <label className="mp-field-label" htmlFor="mp-display-name">
                  Display name
                </label>
                <input
                  id="mp-display-name"
                  name="displayName"
                  type="text"
                  className={cn("mp-input", errors.displayName && "mp-input-invalid")}
                  value={values.displayName}
                  autoComplete="nickname"
                  aria-invalid={errors.displayName ? "true" : undefined}
                  aria-describedby={errors.displayName ? fieldErrorId("displayName") : undefined}
                  onChange={(event) => updateField("displayName", event.target.value)}
                />
                {errors.displayName ? (
                  <p className="mp-field-error" id={fieldErrorId("displayName")} role="alert">
                    {errors.displayName}
                  </p>
                ) : null}
              </div>

              <div className="mp-field">
                <label className="mp-field-label" htmlFor="mp-phone">
                  Phone
                </label>
                <input
                  id="mp-phone"
                  name="phone"
                  type="tel"
                  className={cn("mp-input", errors.phone && "mp-input-invalid")}
                  value={values.phone}
                  autoComplete="tel"
                  aria-invalid={errors.phone ? "true" : undefined}
                  aria-describedby={errors.phone ? fieldErrorId("phone") : undefined}
                  onChange={(event) => updateField("phone", event.target.value)}
                />
                {errors.phone ? (
                  <p className="mp-field-error" id={fieldErrorId("phone")} role="alert">
                    {errors.phone}
                  </p>
                ) : null}
              </div>

              <div className="mp-field">
                <label className="mp-field-label" htmlFor="mp-bio">
                  Bio
                </label>
                <textarea
                  id="mp-bio"
                  name="bio"
                  rows={3}
                  className={cn("mp-input mp-textarea", errors.bio && "mp-input-invalid")}
                  value={values.bio}
                  maxLength={PROFILE_BIO_MAX_LENGTH}
                  aria-invalid={errors.bio ? "true" : undefined}
                  aria-describedby={errors.bio ? fieldErrorId("bio") : "mp-bio-counter"}
                  onChange={(event) => updateField("bio", event.target.value)}
                />
                {errors.bio ? (
                  <p className="mp-field-error" id={fieldErrorId("bio")} role="alert">
                    {errors.bio}
                  </p>
                ) : null}
                <p className="mp-bio-counter" id="mp-bio-counter" aria-live="polite">
                  {values.bio.length} / {PROFILE_BIO_MAX_LENGTH}
                </p>
              </div>
            </div>
          </section>

          <section className="mp-section" aria-labelledby="mp-readonly-heading">
            <SectionHeading id="mp-readonly-heading">Read only</SectionHeading>
            <div className="mp-card mp-readonly-card">
              <dl className="mp-readonly-list">
                {[
                  { label: "Full name", value: profile.fullName },
                  { label: "Email", value: profile.email },
                  { label: "Role", value: profile.role },
                  { label: "Teams", value: profile.teams.map((team) => team.name).join(", ") },
                ].map((field) => (
                  <div key={field.label} className="mp-readonly-field">
                    <dt className="mp-readonly-head">
                      <span className="mp-field-label">{field.label}</span>
                      <span className="mp-readonly-lock">
                        <Lock size={10} strokeWidth={2.4} aria-hidden="true" />
                        Managed by your team lead or an admin
                      </span>
                    </dt>
                    <dd className="mp-readonly-value">{field.value}</dd>
                  </div>
                ))}
              </dl>
            </div>
          </section>
        </div>
      </form>
    </main>
  );
}
