"use client";

import { ShellImage } from "@/components/v2/ShellImage";
import {
  forwardRef,
  useEffect,
  useId,
  useImperativeHandle,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from "react";

type Person = {
  id: string;
  initials: string;
  name: string;
  handle: string;
  online?: boolean;
};

type ConversationKind = "direct" | "group";

export type AddPeopleDialogHandle = {
  open: () => void;
};

type AddPeopleDialogProps = {
  onOpenChange?: (open: boolean) => void;
  onStart?: (kind: ConversationKind, people: Person[]) => void;
};

const PEOPLE: readonly Person[] = [
  { id: "ceren", initials: "CG", name: "Ceren Genc", handle: "@ceren.g", online: true },
  { id: "dina", initials: "DT", name: "Dina Tarek", handle: "@dina.t" },
  { id: "mohamed", initials: "MA", name: "Mohamed Abdelmohsen", handle: "@mo.abdel", online: true },
  { id: "kendra", initials: "KA", name: "Kendra Avery", handle: "@kendra.a" },
  { id: "meryll", initials: "MR", name: "Meryll Robles", handle: "@meryll.r", online: true },
  { id: "paula", initials: "PA", name: "Paula Admin", handle: "@paula.adm" },
];

function pointerOutside(event: PointerEvent, dialog: HTMLDialogElement) {
  const rect = dialog.getBoundingClientRect();
  return (
    event.clientX < rect.left ||
    event.clientX > rect.right ||
    event.clientY < rect.top ||
    event.clientY > rect.bottom
  );
}

export const AddPeopleDialog = forwardRef<AddPeopleDialogHandle, AddPeopleDialogProps>(
  function AddPeopleDialog({ onOpenChange, onStart }, ref) {
    const titleId = useId();
    const searchId = useId();
    const dialogRef = useRef<HTMLDialogElement>(null);
    const startRef = useRef(onStart);
    const [kind, setKind] = useState<ConversationKind>("direct");
    const [selected, setSelected] = useState<string[]>(["ceren"]);
    const [query, setQuery] = useState("");

    useEffect(() => {
      startRef.current = onStart;
    }, [onStart]);

    useEffect(() => {
      const dialog = dialogRef.current;
      if (!dialog || "closedBy" in HTMLDialogElement.prototype) return;

      let pressedOutside = false;
      const onPointerDown = (event: PointerEvent) => {
        pressedOutside = pointerOutside(event, dialog);
      };
      const onPointerUp = (event: PointerEvent) => {
        if (pressedOutside && pointerOutside(event, dialog)) dialog.close();
      };

      dialog.addEventListener("pointerdown", onPointerDown);
      dialog.addEventListener("pointerup", onPointerUp);
      return () => {
        dialog.removeEventListener("pointerdown", onPointerDown);
        dialog.removeEventListener("pointerup", onPointerUp);
      };
    }, []);

    const selectedPeople = useMemo(
      () => PEOPLE.filter((person) => selected.includes(person.id)),
      [selected]
    );

    const visiblePeople = useMemo(() => {
      const needle = query.trim().toLowerCase();
      if (!needle) return PEOPLE;
      return PEOPLE.filter((person) => {
        const haystack = `${person.name} ${person.handle} ${person.initials}`.toLowerCase();
        return haystack.includes(needle);
      });
    }, [query]);

    function reset() {
      setKind("direct");
      setSelected(["ceren"]);
      setQuery("");
    }

    function open() {
      reset();
      const dialog = dialogRef.current;
      if (!dialog) return;
      dialog.showModal();
      dialog.querySelector<HTMLInputElement>("input[type='search']")?.focus();
      onOpenChange?.(true);
    }

    useImperativeHandle(ref, () => ({ open }));

    function closeDialog() {
      const dialog = dialogRef.current;
      if (dialog?.open) dialog.close();
    }

    function chooseKind(next: ConversationKind) {
      setKind(next);
      if (next === "direct") setSelected((current) => current.slice(0, 1));
    }

    function togglePerson(id: string) {
      setSelected((current) => {
        const chosen = current.includes(id);
        if (kind === "direct") return chosen ? [] : [id];
        return chosen ? current.filter((item) => item !== id) : [...current, id];
      });
    }

    function onDialogClose() {
      const dialog = dialogRef.current;
      const value = dialog?.returnValue ?? "";
      if (dialog) dialog.returnValue = "";
      onOpenChange?.(false);
      if (value === "start" && selectedPeople.length > 0) {
        startRef.current?.(kind, selectedPeople);
      }
    }

    function onFooter(event: FormEvent<HTMLFormElement>) {
      event.preventDefault();
      const submitter = (event.nativeEvent as SubmitEvent).submitter;
      const value = submitter instanceof HTMLButtonElement ? submitter.value : "";
      dialogRef.current?.close(value);
    }

    return (
      <dialog
        ref={dialogRef}
        id="fb-chat-add-people"
        className="fb-v2-chat-people"
        aria-labelledby={titleId}
        closedby="any"
        onClose={onDialogClose}
      >
        <div className="fb-v2-chat-people-head">
          <div>
            <h1 id={titleId} className="fb-v2-chat-people-title">
              Add People
            </h1>
            <p className="fb-v2-chat-people-intro">Start a direct message or create a group chat.</p>
          </div>
          <button
            type="button"
            className="fb-v2-chat-people-close"
            aria-label="Close"
            ref={(node) => {
              node?.setAttribute("command", "close");
              node?.setAttribute("commandfor", "fb-chat-add-people");
            }}
            onClick={() => {
              if ("commandForElement" in HTMLButtonElement.prototype) return;
              closeDialog();
            }}
          >
            <ShellImage src="/v2/chat/people/close.svg" width={11.6} height={11.9981} alt="" />
          </button>
        </div>

        <div className="fb-v2-chat-people-rule" role="separator" />

        <div className="fb-v2-chat-people-toggle" role="radiogroup" aria-label="Conversation type">
          <button
            type="button"
            role="radio"
            aria-checked={kind === "direct"}
            onClick={() => chooseKind("direct")}
          >
            Direct message
          </button>
          <button
            type="button"
            role="radio"
            aria-checked={kind === "group"}
            onClick={() => chooseKind("group")}
          >
            Group chat
          </button>
        </div>

        {selectedPeople.length > 0 ? (
          <ul className="fb-v2-chat-people-chips" aria-label="Selected people">
            {selectedPeople.map((person) => (
              <li key={person.id}>
                <span className="fb-v2-chat-people-chip">
                  {person.name}
                  <button type="button" aria-label={`Remove ${person.name}`} onClick={() => togglePerson(person.id)}>
                    <ShellImage
                      src="/v2/chat/people/chip-remove.svg"
                      width={11.3}
                      height={11.6981}
                      alt=""
                    />
                  </button>
                </span>
              </li>
            ))}
          </ul>
        ) : null}

        <form className="fb-v2-chat-people-search" role="search" onSubmit={(event) => event.preventDefault()}>
          <label className="sr-only" htmlFor={searchId}>
            Search people
          </label>
          <span className="fb-v2-chat-people-search-icon">
            <ShellImage src="/v2/chat/people/search-mark.svg" width={11.6} height={11.9981} alt="" />
            <ShellImage
              className="fb-v2-chat-people-search-handle"
              src="/v2/chat/people/search-handle.svg"
              width={5.6}
              height={5.75923}
              alt=""
            />
          </span>
          <input
            id={searchId}
            type="search"
            placeholder="Search people"
            value={query}
            autoComplete="off"
            autoFocus
            onChange={(event) => setQuery(event.target.value)}
          />
        </form>

        {visiblePeople.length === 0 ? (
          <p className="fb-v2-chat-people-empty">No people match your search.</p>
        ) : (
          <ul className="fb-v2-chat-people-list" aria-label="People">
            {visiblePeople.map((person) => {
              const isSelected = selected.includes(person.id);
              return (
                <li key={person.id}>
                  <label className={isSelected ? "fb-v2-chat-people-row is-selected" : "fb-v2-chat-people-row"}>
                    <input
                      type="checkbox"
                      checked={isSelected}
                      onChange={() => togglePerson(person.id)}
                    />
                    <span className="fb-v2-chat-people-avatar">
                      <ShellImage src="/v2/chat/people/avatar.svg" width={32} height={33.2738} alt="" />
                      <span className="fb-v2-chat-people-initials" aria-hidden="true">
                        {person.initials}
                      </span>
                      {person.online ? (
                        <ShellImage
                          className="fb-v2-chat-people-online"
                          src="/v2/chat/people/online.svg"
                          width={10.5}
                          height={10.8583}
                          alt=""
                        />
                      ) : null}
                    </span>
                    <span className="fb-v2-chat-people-id">
                      <span className="fb-v2-chat-people-name">
                        {person.name}
                        {person.online ? <span className="sr-only">, online</span> : null}
                      </span>
                      <span className="fb-v2-chat-people-handle">{person.handle}</span>
                    </span>
                    <span className="fb-v2-chat-people-box" aria-hidden="true">
                      <ShellImage
                        src={
                          isSelected
                            ? "/v2/chat/people/checkbox-checked.svg"
                            : "/v2/chat/people/checkbox-idle.svg"
                        }
                        width={19.4}
                        height={20.1165}
                        alt=""
                      />
                      {isSelected ? (
                        <ShellImage
                          className="fb-v2-chat-people-tick"
                          src="/v2/chat/people/check.svg"
                          width={13}
                          height={10.3185}
                          alt=""
                        />
                      ) : null}
                    </span>
                  </label>
                </li>
              );
            })}
          </ul>
        )}

        <div className="fb-v2-chat-people-rule" role="separator" />

        <form method="dialog" className="fb-v2-chat-people-actions" onSubmit={onFooter}>
          <button type="submit" value="cancel" className="fb-v2-chat-people-cancel">
            Cancel
          </button>
          <button
            type="submit"
            value="start"
            className="fb-v2-chat-people-start"
            disabled={selectedPeople.length === 0}
          >
            {kind === "direct" ? "Start direct message" : "Start group chat"}
          </button>
        </form>
      </dialog>
    );
  }
);
