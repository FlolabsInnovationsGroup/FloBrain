"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { InternCard } from "../InternCard";
import { mockInterns } from "../mockData";
import { fetchInterns, v2Keys } from "@/lib/v2-api";

type FilterBoxProps = {
  count: number;
  label: string;
  active: boolean;
  title: string;
  onSelect: () => void;
};

function FilterBox({ count, label, active, title, onSelect }: FilterBoxProps) {
  return (
    <button
      type="button"
      aria-pressed={active}
      title={title}
      onClick={onSelect}
      className={`flex h-8 items-center gap-2 whitespace-nowrap rounded-[5px] border px-3 transition-colors ${
        active
          ? "border-[var(--fb-v2-focus-ring)] bg-[var(--fb-v2-accent-subtle)]"
          : "border-[var(--fb-v2-border)] hover:border-[var(--fb-v2-text-muted)]"
      }`}
    >
      <span className="text-sm font-bold leading-none tabular-nums text-[var(--fb-v2-heading)]">
        {count}
      </span>
      <span className="text-[11px] font-medium leading-none text-[var(--fb-v2-text-muted)]">
        {label}
      </span>
    </button>
  );
}

export function InternsHome() {
  const [activeTeam, setActiveTeam] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: v2Keys.interns,
    queryFn: fetchInterns,
  });

  const apiInterns = data ?? [];
  // Fall back to sample interns when the API is unavailable or returns nothing.
  const interns = !isLoading && apiInterns.length === 0 ? mockInterns : apiInterns;

  const teamCounts = useMemo(() => {
    const counts = new Map<string, number>();

    interns.forEach((intern) => {
      const team = intern.team?.trim();
      if (!team) return;
      counts.set(team, (counts.get(team) ?? 0) + 1);
    });

    return Array.from(counts, ([team, count]) => ({ team, count }));
  }, [interns]);

  const filteredInterns = useMemo(
    () => (activeTeam ? interns.filter((intern) => intern.team?.trim() === activeTeam) : interns),
    [interns, activeTeam]
  );

  if (isLoading) {
    return (
      <main className="h-full w-full px-2 py-4 md:py-5">
        <p className="text-sm text-center" style={{ color: "var(--fb-v2-text-muted)" }}>
          Loading interns…
        </p>
      </main>
    );
  }

  return (
    <main className="flex h-full w-full flex-col">
      <div className="mx-auto w-full max-w-[1200px] flex-1 px-2 pb-4 pt-4 md:pb-5 md:pt-5">
        <div className="mb-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="shrink-0 text-sm font-semibold text-[var(--fb-v2-text)]">
            {filteredInterns.length} interns
          </h2>

          <ul
            aria-label="Interns per team"
            className="flex flex-wrap justify-start gap-2 sm:justify-end"
          >
            <li>
              <FilterBox
                count={interns.length}
                label="All"
                active={activeTeam === null}
                title="Show all interns"
                onSelect={() => setActiveTeam(null)}
              />
            </li>

            {teamCounts.map(({ team, count }) => {
              const isActive = activeTeam === team;

              return (
                <li key={team}>
                  <FilterBox
                    count={count}
                    label={team}
                    active={isActive}
                    title={isActive ? "Clear team filter" : `Show ${team} interns`}
                    onSelect={() => setActiveTeam((current) => (current === team ? null : team))}
                  />
                </li>
              );
            })}
          </ul>
        </div>

        <div className="grid grid-cols-1 items-stretch gap-6 md:grid-cols-2 lg:grid-cols-3">
          {filteredInterns.map((intern) => (
            <InternCard key={intern.id} intern={intern} />
          ))}
        </div>
      </div>
    </main>
  );
}
