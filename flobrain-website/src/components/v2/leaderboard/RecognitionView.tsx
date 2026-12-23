"use client";

import { Check, ChevronDown, ChevronUp, Gift, UserPlus } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type MouseEvent } from "react";

import { cn } from "@/lib/utils";

import { InitialAvatar } from "./primitives";
import type { LeaderboardOverviewData, NominationFormData } from "./mockData";

type RecognitionViewProps = {
  data: NominationFormData;
  recognition: LeaderboardOverviewData["recognition"];
  view: "wall" | "form";
};

export function RecognitionView({ data, recognition, view }: RecognitionViewProps) {
  const [expanded, setExpanded] = useState(true);
  const [showSuccess, setShowSuccess] = useState(false);
  const formRef = useRef<HTMLFormElement>(null);
  const nomineeRef = useRef<HTMLInputElement>(null);
  const submitRef = useRef<HTMLButtonElement>(null);
  const actionRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!showSuccess) return;

    actionRef.current?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setShowSuccess(false);
        submitRef.current?.focus();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [showSuccess]);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setShowSuccess(true);
  };

  const handleNominateAnother = () => {
    setShowSuccess(false);
    formRef.current?.reset();
    setExpanded(true);
    nomineeRef.current?.focus();
  };

  const handleOverlayClick = (event: MouseEvent<HTMLDivElement>) => {
    if (event.target === event.currentTarget) {
      setShowSuccess(false);
      submitRef.current?.focus();
    }
  };

  if (view === "wall") {
    return (
      <div className="lb-recognition-view lb-recognition-view-wall" id="lb-panel-recognition">
        <section
          className="lb-panel lb-recognition-panel"
          aria-labelledby="lb-recognition-wall-title"
        >
          <header className="lb-panel-head">
            <h3 id="lb-recognition-wall-title" className="lb-section-title">
              Peer Recognition Wall
            </h3>
            <span className="lb-section-meta">{recognition.meta}</span>
          </header>
          <ul className="lb-recognition-grid">
            {recognition.cards.map((card) => (
              <li key={card.id} className="lb-recognition-card">
                <div className="lb-recognition-head">
                  <InitialAvatar initials={card.initials} tone={card.tone} size={32} />
                  <div className="lb-recognition-person">
                    <p className="lb-recognition-name">{card.name}</p>
                    <p className="lb-recognition-headline">{card.headline}</p>
                  </div>
                </div>
                <p className="lb-recognition-quote">{card.quote}</p>
                <p className="lb-recognition-footer">Nominated by {card.nominatedBy}</p>
              </li>
            ))}
          </ul>
        </section>
      </div>
    );
  }

  return (
    <>
      <div className="lb-recognition-view lb-recognition-view-form" id="lb-panel-recognition">
        <section className="lb-nominate" aria-labelledby="lb-nominate-title">
          <header className="lb-nominate-head">
            <span className="lb-nominate-icon" aria-hidden="true">
              <UserPlus size={26} strokeWidth={1.9} />
            </span>
            <div className="lb-nominate-heading">
              <h3 id="lb-nominate-title" className="lb-nominate-title">
                {data.title}
              </h3>
              <p className="lb-nominate-subtitle">{data.subtitle}</p>
            </div>
            <button
              type="button"
              className="lb-nominate-toggle"
              aria-expanded={expanded}
              aria-controls="lb-nominate-form"
              aria-label={expanded ? data.collapseLabel : data.expandLabel}
              onClick={() => setExpanded((value) => !value)}
            >
              <ChevronUp
                size={20}
                strokeWidth={2}
                className={cn(
                  "lb-nominate-chevron",
                  !expanded && "lb-nominate-chevron-collapsed"
                )}
                aria-hidden="true"
              />
            </button>
          </header>

          {expanded ? (
            <form
              id="lb-nominate-form"
              ref={formRef}
              className="lb-nominate-form"
              onSubmit={handleSubmit}
            >
              <div className="lb-form-row">
                <div className="lb-field">
                  <label htmlFor="nominee-name">{data.nomineeLabel}</label>
                  <input
                    ref={nomineeRef}
                    id="nominee-name"
                    name="nomineeName"
                    type="text"
                    placeholder={data.nomineePlaceholder}
                  />
                </div>
                <div className="lb-field">
                  <label htmlFor="nominee-team">{data.teamLabel}</label>
                  <div className="lb-select-wrap">
                    <select id="nominee-team" name="team" defaultValue="">
                      <option value="" disabled>
                        {data.teamPlaceholder}
                      </option>
                      {data.teams.map((team) => (
                        <option key={team} value={team}>
                          {team}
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

              {data.fields.map((field) => (
                <div className="lb-field" key={field.id}>
                  <label htmlFor={`nomination-${field.id}`}>{field.label}</label>
                  <textarea
                    id={`nomination-${field.id}`}
                    name={field.id}
                    rows={2}
                    placeholder={field.placeholder}
                  />
                </div>
              ))}

              <div className="lb-nominate-footer">
                <p className="lb-nominate-reward">
                  <Gift size={18} strokeWidth={2} aria-hidden="true" />
                  <span>
                    {data.rewardPrefix} <strong>{data.rewardAmount}</strong>{" "}
                    {data.rewardSuffix}
                  </span>
                </p>
                <button
                  ref={submitRef}
                  type="submit"
                  className="lb-primary-button lb-submit-button"
                >
                  {data.submitLabel}
                </button>
              </div>
            </form>
          ) : null}
        </section>
      </div>

      {showSuccess ? (
        <div className="lb-modal-overlay" onClick={handleOverlayClick}>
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
              {data.success.title}
            </h3>
            <p id="lb-success-desc" className="lb-success-desc">
              {data.success.description}
            </p>
            <button
              ref={actionRef}
              type="button"
              className="lb-success-action"
              onClick={handleNominateAnother}
            >
              {data.success.actionLabel}
            </button>
            <p className="lb-success-reward">{data.success.rewardLabel}</p>
          </div>
        </div>
      ) : null}
    </>
  );
}
