"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { Check, ChevronDown } from "lucide-react";
import type { ChatModelOption } from "./chatTypes";

type ModelPickerProps = {
  options: ChatModelOption[];
  value: string;
  disabled?: boolean;
  onChange: (value: string) => void;
};

/**
 * Model list for the composer ("Model list open" frame). It opens upward, above
 * the toolbar. The options come from the caller, so it lists only what the
 * backend can really serve.
 */
export function ModelPicker({ options, value, disabled = false, onChange }: ModelPickerProps) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const listId = useId();
  const selectedIndex = Math.max(
    0,
    options.findIndex((option) => option.value === value)
  );
  const selected = options[selectedIndex];

  useEffect(() => {
    if (!open) return;
    listRef.current?.focus();
    function closeOnOutsidePress(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", closeOnOutsidePress);
    return () => document.removeEventListener("mousedown", closeOnOutsidePress);
  }, [open]);

  function openList() {
    setActive(selectedIndex);
    setOpen(true);
  }

  function close(returnFocus: boolean) {
    setOpen(false);
    if (returnFocus) buttonRef.current?.focus();
  }

  function choose(index: number) {
    const option = options[index];
    if (option) onChange(option.value);
    close(true);
  }

  function handleButtonKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      openList();
    }
  }

  function handleListKeyDown(event: KeyboardEvent<HTMLUListElement>) {
    const last = options.length - 1;
    switch (event.key) {
      case "ArrowDown":
        event.preventDefault();
        setActive((index) => Math.min(last, index + 1));
        break;
      case "ArrowUp":
        event.preventDefault();
        setActive((index) => Math.max(0, index - 1));
        break;
      case "Home":
        event.preventDefault();
        setActive(0);
        break;
      case "End":
        event.preventDefault();
        setActive(last);
        break;
      case "Enter":
      case " ":
        event.preventDefault();
        choose(active);
        break;
      case "Escape":
        event.preventDefault();
        close(true);
        break;
      case "Tab":
        close(false);
        break;
      default:
    }
  }

  if (!selected) return null;

  return (
    <div ref={rootRef} className="fb-v2-chat-model-wrap">
      <button
        ref={buttonRef}
        type="button"
        className="fb-v2-chat-model"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listId : undefined}
        aria-label={`Model: ${selected.label}`}
        disabled={disabled}
        onClick={() => (open ? close(false) : openList())}
        onKeyDown={handleButtonKeyDown}
      >
        <span className="fb-v2-chat-model-value">{selected.label}</span>
        <ChevronDown size={14} strokeWidth={2} aria-hidden="true" />
      </button>
      {open ? (
        <div className="fb-v2-chat-model-menu">
          <p className="fb-v2-chat-model-kicker" aria-hidden="true">
            Your models
          </p>
          <ul
            ref={listRef}
            id={listId}
            role="listbox"
            aria-label="Choose a model"
            aria-activedescendant={`${listId}-${active}`}
            tabIndex={-1}
            className="fb-v2-chat-model-list"
            onKeyDown={handleListKeyDown}
          >
            {options.map((option, index) => (
              <li
                key={option.value}
                id={`${listId}-${index}`}
                role="option"
                aria-selected={option.value === selected.value}
                data-active={index === active ? "true" : undefined}
                className="fb-v2-chat-model-option"
                onMouseEnter={() => setActive(index)}
                onClick={() => choose(index)}
              >
                <span className="fb-v2-chat-model-option-text">
                  <span className="fb-v2-chat-model-option-label">{option.label}</span>
                  {option.description ? (
                    <span className="fb-v2-chat-model-option-note">{option.description}</span>
                  ) : null}
                </span>
                {option.value === selected.value ? (
                  <Check size={16} strokeWidth={2} aria-hidden="true" />
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
