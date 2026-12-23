"use client";

import { useId, useState, type FocusEvent, type KeyboardEvent } from "react";
import { Check, ChevronDown, X } from "lucide-react";

import type { Member } from "./types";

const LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("");

type MemberMultiSelectProps = {
  id: string;
  label: string;
  /** People matching the current search (the server does the text search). */
  members: Member[];
  selected: Member[];
  onChange: (selected: Member[]) => void;
  query: string;
  onQueryChange: (query: string) => void;
  loading?: boolean;
  errorText?: string;
};

// Searchable multi-select: type to search the directory or pick a letter to filter, then toggle people.
export default function MemberMultiSelect({
  id,
  label,
  members,
  selected,
  onChange,
  query,
  onQueryChange,
  loading = false,
  errorText,
}: MemberMultiSelectProps) {
  const listId = useId();
  const setQuery = onQueryChange;
  const [letter, setLetter] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);

  const options = members.filter(
    (member) => !letter || member.name.toUpperCase().startsWith(letter)
  );
  const selectedIds = selected.map((member) => member.id);
  const activeOption = open ? options[activeIndex] : undefined;

  function toggle(member: Member) {
    onChange(
      selectedIds.includes(member.id)
        ? selected.filter((item) => item.id !== member.id)
        : [...selected, member]
    );
  }

  function openList() {
    setOpen(true);
    setActiveIndex(0);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (!open) return openList();
      const step = event.key === "ArrowDown" ? 1 : -1;
      setActiveIndex((index) => (index + step + options.length) % Math.max(options.length, 1));
    } else if (event.key === "Enter" && open) {
      // Enter picks the highlighted member instead of submitting the form.
      event.preventDefault();
      if (activeOption) toggle(activeOption);
    }
  }

  // Escape works from the search box and from the letter buttons, which also open the list.
  function handleEscape(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Escape" && open) {
      event.preventDefault();
      setOpen(false);
    }
  }

  // Close once focus leaves the letters, search box and list together.
  function handleBlur(event: FocusEvent<HTMLDivElement>) {
    if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
  }

  return (
    <div onBlur={handleBlur} onKeyDown={handleEscape}>
      <div className="fb-v2-member-label-row">
        <label htmlFor={id} className="fb-v2-label fb-v2-form-label">
          {label}
        </label>
        <div role="group" aria-label="Filter members by first letter" className="fb-v2-letters">
          {LETTERS.map((item) => (
            <button
              key={item}
              type="button"
              aria-pressed={letter === item}
              className="fb-v2-letter"
              onClick={() => {
                setLetter(letter === item ? null : item);
                openList();
              }}
            >
              {item}
            </button>
          ))}
        </div>
      </div>

      <div className="fb-v2-combobox">
        <input
          id={id}
          type="text"
          role="combobox"
          aria-expanded={open}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={activeOption ? `${listId}-${activeOption.id}` : undefined}
          autoComplete="off"
          placeholder="Search members"
          maxLength={100}
          className="fb-v2-input fb-v2-form-input fb-v2-select-input"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            openList();
          }}
          onClick={openList}
          onKeyDown={handleKeyDown}
        />
        <button
          type="button"
          tabIndex={-1}
          aria-label={open ? "Hide members" : "Show members"}
          className="fb-v2-select-icon fb-v2-combobox-toggle"
          onMouseDown={(event) => event.preventDefault()}
          onClick={() => (open ? setOpen(false) : openList())}
        >
          <ChevronDown size={16} />
        </button>

        {open && (
          <ul
            id={listId}
            role="listbox"
            aria-multiselectable="true"
            aria-label={label}
            className="fb-v2-listbox"
          >
            {errorText ? (
              <li className="fb-v2-option-empty" role="alert">
                {errorText}
              </li>
            ) : options.length === 0 ? (
              <li className="fb-v2-option-empty">{loading ? "Searching…" : "No members match."}</li>
            ) : null}
            {options.map((member, index) => {
              const selected = selectedIds.includes(member.id);
              return (
                <li
                  key={member.id}
                  id={`${listId}-${member.id}`}
                  role="option"
                  aria-selected={selected}
                  data-active={index === activeIndex}
                  className="fb-v2-option"
                  onMouseDown={(event) => event.preventDefault()}
                  onMouseEnter={() => setActiveIndex(index)}
                  onClick={() => toggle(member)}
                >
                  <span className="fb-v2-option-check" aria-hidden="true">
                    {selected && <Check size={12} />}
                  </span>
                  {member.name}
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {selected.length > 0 && (
        <ul aria-label={`Selected ${label.replace(/^Add /i, "")}`} className="fb-v2-chips">
          {selected.map((member) => (
            <li key={member.id} className="fb-v2-chip">
              {member.name}
              <button
                type="button"
                aria-label={`Remove ${member.name}`}
                className="fb-v2-chip-remove"
                onClick={() => toggle(member)}
              >
                <X size={12} />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
