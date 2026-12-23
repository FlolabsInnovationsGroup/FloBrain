"use client";

import { useDeferredValue, useId, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search, X } from "lucide-react";
import { fetchUserDirectory, usersKeys } from "@/lib/api/users";
import { apiErrorMessage } from "@/lib/api/common";
import type { PickedPerson } from "./eventForm";

type AttendeePickerProps = {
  value: PickedPerson[];
  onChange: (next: PickedPerson[]) => void;
  max: number;
  error?: string;
};

/** Invitee picker backed by the user directory (GET /api/users/). */
export function AttendeePicker({ value, onChange, max, error }: AttendeePickerProps) {
  const inputId = useId();
  const [search, setSearch] = useState("");
  const deferredSearch = useDeferredValue(search.trim());
  const query = { search: deferredSearch, page_size: 8 };

  const directory = useQuery({
    queryKey: usersKeys.directory(query),
    queryFn: () => fetchUserDirectory(query),
    staleTime: 30_000,
  });

  const selectedIds = new Set(value.map((person) => person.id));
  const options = (directory.data?.results ?? []).filter((user) => !selectedIds.has(user.id));
  const full = value.length >= max;

  return (
    <div className="space-y-1.5">
      <label htmlFor={inputId} className="text-[11px] font-semibold" style={{ color: "var(--fb-v2-text-muted)" }}>
        Invitees
      </label>

      {value.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label="Selected invitees">
          {value.map((person) => (
            <li
              key={person.id}
              className="flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px]"
              style={{ background: "var(--fb-v2-accent-subtle)", color: "var(--fb-v2-text)" }}
            >
              {person.name}
              <button
                type="button"
                onClick={() => onChange(value.filter((item) => item.id !== person.id))}
                aria-label={`Remove ${person.name}`}
                className="cursor-pointer rounded-full p-0.5 hover:opacity-70"
              >
                <X size={11} />
              </button>
            </li>
          ))}
        </ul>
      )}

      <span className="relative block">
        <Search
          size={14}
          className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2"
          style={{ color: "var(--fb-v2-text-subtle)" }}
        />
        <input
          id={inputId}
          type="search"
          value={search}
          maxLength={100}
          disabled={full}
          onChange={(event) => setSearch(event.target.value)}
          placeholder={full ? `Up to ${max} invitees` : "Search people by name or email"}
          className="fb-v2-input"
          style={{ paddingLeft: "2rem" }}
          autoComplete="off"
        />
      </span>

      {!full && (
        <div
          className="max-h-36 overflow-y-auto rounded-md border"
          style={{ borderColor: "var(--fb-v2-border)", background: "var(--fb-v2-input-bg)" }}
        >
          {directory.isLoading && (
            <p className="px-3 py-2 text-[11px]" style={{ color: "var(--fb-v2-text-subtle)" }}>
              Searching...
            </p>
          )}
          {directory.isError && (
            <p className="px-3 py-2 text-[11px]" style={{ color: "var(--fb-v2-error)" }}>
              {apiErrorMessage(directory.error, "Could not load people.")}
            </p>
          )}
          {directory.isSuccess && options.length === 0 && (
            <p className="px-3 py-2 text-[11px]" style={{ color: "var(--fb-v2-text-subtle)" }}>
              {deferredSearch ? "No people match this search." : "No more people to invite."}
            </p>
          )}
          {options.map((user) => (
            <button
              key={user.id}
              type="button"
              onClick={() => {
                onChange([...value, { id: user.id, name: user.name }]);
                setSearch("");
              }}
              className="flex w-full cursor-pointer items-center gap-2 px-3 py-1.5 text-left text-xs transition-colors hover:bg-[var(--fb-v2-accent-subtle)]"
            >
              <span
                className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[9px] font-semibold"
                style={{ background: "var(--fb-v2-accent)", color: "var(--fb-v2-on-accent)" }}
                aria-hidden
              >
                {user.initials}
              </span>
              <span className="min-w-0 flex-1 truncate">{user.name}</span>
              <span className="truncate text-[10px]" style={{ color: "var(--fb-v2-text-subtle)" }}>
                {user.email}
              </span>
            </button>
          ))}
        </div>
      )}

      {error && (
        <p className="text-[11px]" style={{ color: "var(--fb-v2-error)" }}>
          {error}
        </p>
      )}
    </div>
  );
}
