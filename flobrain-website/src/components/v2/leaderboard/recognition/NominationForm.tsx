"use client";

import { Check, ChevronDown, ChevronUp, Gift, UserPlus } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { useDirectorySearch } from "@/components/v2/form/useDirectorySearch";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { apiErrorMessage, apiFieldErrors } from "@/lib/api/common";
import {
  RECOGNITION_MESSAGE_MAX,
  RECOGNITION_TITLE_MAX,
  rewardsKeys,
  submitNomination,
} from "@/lib/api/rewards";

import { formatFloCash } from "../format";
import type { RecognitionCategory } from "../types";
import { RECOGNITION_CATEGORY_LABEL } from "./RecognitionCard";

type NominationFormProps = {
  onClose: () => void;
  /** FloCash paid once the nomination is approved. The line is hidden when 0. */
  reward?: number;
};

const FIELD_LABELS: Record<string, string> = {
  title: "Headline",
  message: "What did they do?",
};

/** One readable message; text fields are named because the API only says "this field". */
function nominationError(error: unknown): string {
  const [field, message] = Object.entries(apiFieldErrors(error))[0] ?? [];
  if (!field) return apiErrorMessage(error, "The nomination could not be sent.");
  return field in FIELD_LABELS ? `${FIELD_LABELS[field]}: ${message}` : message;
}

/** "Nominate a Teammate": POST /api/recognitions/. */
export function NominationForm({ onClose, reward = 0 }: NominationFormProps) {
  const queryClient = useQueryClient();
  const { data: currentUser } = useCurrentUser();
  const [search, setSearch] = useState("");
  const [nomineeId, setNomineeId] = useState("");
  const directory = useDirectorySearch(search);
  const people = directory.users.filter((person) => person.id !== currentUser?.id);

  const formRef = useRef<HTMLFormElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const actionRef = useRef<HTMLButtonElement>(null);
  // isPending only changes on the next render, too late for a double click.
  const sendingRef = useRef(false);

  const nomination = useMutation({
    mutationFn: submitNomination,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: rewardsKeys.recognitions });
      void queryClient.invalidateQueries({ queryKey: rewardsKeys.floCash });
    },
    onSettled: () => {
      sendingRef.current = false;
    },
  });
  const sent = nomination.isSuccess;

  useEffect(() => searchRef.current?.focus(), []);

  useEffect(() => {
    if (!sent) return;
    actionRef.current?.focus();
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [sent, onClose]);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (sendingRef.current) return;
    sendingRef.current = true;
    const form = new FormData(event.currentTarget);
    nomination.mutate({
      nominee_id: nomineeId,
      category: form.get("category") as RecognitionCategory,
      title: String(form.get("title")).trim(),
      message: String(form.get("message")).trim(),
    });
  };

  const handleNominateAnother = () => {
    nomination.reset();
    formRef.current?.reset();
    setSearch("");
    setNomineeId("");
    searchRef.current?.focus();
  };

  const error = nomination.error
    ? nominationError(nomination.error)
    : directory.isError
      ? "Your teammates could not be loaded. Please try again."
      : "";

  let nomineePlaceholder = "Select a teammate...";
  if (directory.isLoading) nomineePlaceholder = "Loading...";
  else if (people.length === 0) nomineePlaceholder = "No teammates found";

  return (
    <>
      <section className="lb-nominate" aria-labelledby="lb-nominate-title">
        <header className="lb-nominate-head">
          <span className="lb-nominate-icon" aria-hidden="true">
            <UserPlus size={26} strokeWidth={1.9} />
          </span>
          <div className="lb-nominate-heading">
            <h3 id="lb-nominate-title" className="lb-nominate-title">
              Nominate a Teammate
            </h3>
            <p className="lb-nominate-subtitle">Recognise someone who went above and beyond</p>
          </div>
          <button
            type="button"
            className="lb-nominate-toggle"
            aria-label="Close nomination form"
            onClick={onClose}
          >
            <ChevronUp size={20} strokeWidth={2} aria-hidden="true" />
          </button>
        </header>

        <form ref={formRef} className="lb-nominate-form" onSubmit={handleSubmit}>
          <div className="lb-form-row">
            <div className="lb-field">
              <label htmlFor="nomination-search">Find by name</label>
              <input
                ref={searchRef}
                id="nomination-search"
                type="search"
                placeholder="Who deserves a shout-out?"
                autoComplete="off"
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value);
                  setNomineeId("");
                }}
              />
            </div>
            <div className="lb-field">
              <label htmlFor="nomination-nominee">Teammate</label>
              <div className="lb-select-wrap">
                <select
                  id="nomination-nominee"
                  required
                  value={nomineeId}
                  onChange={(event) => setNomineeId(event.target.value)}
                >
                  <option value="" disabled>
                    {nomineePlaceholder}
                  </option>
                  {people.map((person) => (
                    <option key={person.id} value={person.id}>
                      {person.name}
                      {person.teams.length > 0
                        ? ` (${person.teams.map((team) => team.name).join(", ")})`
                        : ""}
                    </option>
                  ))}
                </select>
                <ChevronDown
                  size={18}
                  strokeWidth={2}
                  className="lb-select-chevron"
                  aria-hidden="true"
                />
              </div>
            </div>
          </div>

          <div className="lb-form-row">
            <div className="lb-field">
              <label htmlFor="nomination-category">What for</label>
              <div className="lb-select-wrap">
                <select id="nomination-category" name="category" required defaultValue="">
                  <option value="" disabled>
                    Select a category...
                  </option>
                  {Object.entries(RECOGNITION_CATEGORY_LABEL).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
                <ChevronDown
                  size={18}
                  strokeWidth={2}
                  className="lb-select-chevron"
                  aria-hidden="true"
                />
              </div>
            </div>
            <div className="lb-field">
              <label htmlFor="nomination-title">Headline</label>
              <input
                id="nomination-title"
                name="title"
                type="text"
                required
                maxLength={RECOGNITION_TITLE_MAX}
                placeholder="Carried the Robotics sprint"
              />
            </div>
          </div>

          <div className="lb-field">
            <label htmlFor="nomination-message">What did they do?</label>
            <textarea
              id="nomination-message"
              name="message"
              rows={4}
              required
              maxLength={RECOGNITION_MESSAGE_MAX}
              placeholder="How did they move the team forward?"
            />
          </div>

          {error ? (
            <p role="alert" className="fb-v2-lb-error">
              {error}
            </p>
          ) : null}

          <div className="lb-nominate-footer">
            {reward > 0 ? (
              <p className="lb-nominate-reward">
                <Gift size={18} strokeWidth={2} aria-hidden="true" />
                <span>
                  An approved nomination earns <strong>{formatFloCash(reward)}</strong>
                </span>
              </p>
            ) : null}
            <button
              type="submit"
              className="lb-primary-button lb-submit-button"
              disabled={nomination.isPending}
            >
              {nomination.isPending ? "Sending..." : "Submit Nomination"}
            </button>
          </div>
        </form>
      </section>

      {nomination.data ? (
        <div
          className="lb-modal-overlay"
          onClick={(event) => {
            if (event.target === event.currentTarget) onClose();
          }}
        >
          <div
            className="lb-success-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="lb-success-title"
            aria-describedby="lb-success-desc"
          >
            <span className="lb-success-icon" aria-hidden="true">
              <Check size={34} strokeWidth={2.8} />
            </span>
            <h3 id="lb-success-title" className="lb-success-title">
              Nomination sent
            </h3>
            <p id="lb-success-desc" className="lb-success-desc">
              {nomination.data.status === "approved"
                ? "It is now on the Peer Recognition Wall."
                : "It will appear on the Peer Recognition Wall once it is approved."}
            </p>
            {nomination.data.nominationsLeftThisWeek > 0 ? (
              <button
                ref={actionRef}
                type="button"
                className="lb-success-action"
                onClick={handleNominateAnother}
              >
                Nominate someone else
              </button>
            ) : (
              <button ref={actionRef} type="button" className="lb-success-action" onClick={onClose}>
                Done
              </button>
            )}
          </div>
        </div>
      ) : null}
    </>
  );
}
