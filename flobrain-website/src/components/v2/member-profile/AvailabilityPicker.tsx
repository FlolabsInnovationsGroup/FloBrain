"use client";

import { Check, ChevronDown, Lock } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";

import { cn } from "@/lib/utils";

import { AVAILABILITY_OPTIONS } from "./mockData";
import { AVAILABILITY_META } from "./primitives";
import type { AvailabilityStatus } from "./types";

export function AvailabilityPicker({
  availability,
  label,
  defaultOpen = false,
  onSelect,
}: {
  availability: Exclude<AvailabilityStatus, "hidden">;
  label: string;
  defaultOpen?: boolean;
  onSelect: (next: Exclude<AvailabilityStatus, "hidden">) => void;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const rootRef = useRef<HTMLDivElement>(null);
  const listId = useId();
  const meta = AVAILABILITY_META[availability];

  useEffect(() => {
    if (!open) return;

    function handlePointer(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    }

    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }

    document.addEventListener("mousedown", handlePointer);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handlePointer);
      document.removeEventListener("keydown", handleKey);
    };
  }, [open]);

  return (
    <div className="mp-availability" ref={rootRef}>
      <button
        type="button"
        className={cn("mp-pill mp-availability-trigger", `mp-pill-${meta.tone}`)}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listId}
        onClick={() => setOpen((current) => !current)}
      >
        {meta.showDot ? <span className="mp-pill-dot" aria-hidden="true" /> : null}
        {label}
        <ChevronDown size={13} aria-hidden="true" />
      </button>

      {open ? (
        <div className="mp-availability-menu" id={listId} role="listbox" aria-label="Availability">
          {AVAILABILITY_OPTIONS.map((option) => {
            const selected = option.value === availability;
            const optionMeta = AVAILABILITY_META[option.value];
            return (
              <button
                key={option.value}
                type="button"
                role="option"
                aria-selected={selected}
                className={cn(
                  "mp-availability-option",
                  selected && "mp-availability-option-selected"
                )}
                onClick={() => {
                  setOpen(false);
                  onSelect(option.value);
                }}
              >
                <span
                  className={cn(
                    "mp-availability-option-dot",
                    `mp-availability-option-dot-${optionMeta.tone}`
                  )}
                  aria-hidden="true"
                />
                <span className="mp-availability-option-copy">
                  <span className="mp-availability-option-label">{option.label}</span>
                  <span className="mp-availability-option-description">{option.description}</span>
                </span>
                {selected ? (
                  <Check size={14} aria-hidden="true" className="mp-availability-check" />
                ) : null}
              </button>
            );
          })}
          <p className="mp-availability-footnote">
            <Lock size={10} strokeWidth={2.4} aria-hidden="true" />
            Membership (Active member) is set by your team lead or an admin.
          </p>
        </div>
      ) : null}
    </div>
  );
}
