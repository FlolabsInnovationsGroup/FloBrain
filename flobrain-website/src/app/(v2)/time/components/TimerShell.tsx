
"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pause, Play, Square, X } from "lucide-react";
import { DesignScrollbar } from "@/components/v2/tasks/DesignScrollbar";
import {
  fetchProjects,
  fetchTasksAssignedToMe,
  v2Keys,
  type ProjectApi,
} from "@/lib/v2-api";
import { LogTimeModal, StopSaveModal } from "./TimerModals";
import {
  type TimeEntry,
  HISTORY_TAB_EVENT,
  fetchRunningEntry,
  formatClock,
  startTimer,
  stopTimer,
  pauseTimer,
  resumeTimer,
} from "./timeEntries";
import "./timer.css";

type Aside = { text?: string; pill?: string } | null;
const AsideContext = createContext<(aside: Aside) => void>(() => {});

export function TimerAside({ text, pill }: { text?: string; pill?: string }) {
  const setAside = useContext(AsideContext);

  useEffect(() => {
    setAside({ text, pill });
    return () => setAside(null);
  }, [setAside, text, pill]);

  return null;
}

type Paused = {
  taskId: number | null;
  projectId: number | null;
  title: string;
  carry: number;
};

const SUB_TABS = [
  { label: "Projects", href: "/time/projects" },
  { label: "Goals", href: "/time/goals" },
  { label: "History", href: "/time/history" },
] as const;

export function TimerShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const queryClient = useQueryClient();

  const [aside, setAside] = useState<Aside>(null);
  const [taskText, setTaskText] = useState("");
  const [project, setProject] = useState<ProjectApi | null>(null);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [logOpen, setLogOpen] = useState(false);
  const [paused, setPaused] = useState<Paused | null>(null);
  const [saved, setSaved] = useState<{ entry: TimeEntry; seconds: number } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [carry, setCarry] = useState(0);
  const [now, setNow] = useState(() => Date.now());

  const running = useQuery({
    queryKey: ["v2", "time", "running"],
    queryFn: fetchRunningEntry,
  });

  const runningEntry = running.data ?? null;

  const tasks = useQuery({
    queryKey: v2Keys.tasksAssignedToMe,
    queryFn: fetchTasksAssignedToMe,
    enabled: !!taskText,
  });

  const projects = useQuery({
    queryKey: v2Keys.projects,
    queryFn: fetchProjects,
    enabled: pickerOpen || logOpen,
  });

  useEffect(() => {
    if (!runningEntry) return;

    const id = window.setInterval(() => setNow(Date.now()), 1000);

    return () => window.clearInterval(id);
  }, [runningEntry]);

  const refresh = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ["v2", "time"] });
  }, [queryClient]);

  function describeError(err: unknown, fallback: string) {
    const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
    return detail ?? fallback;
  }

  const start = useMutation({
    mutationFn: (vars: {
      taskId: number | null;
      projectId: number | null;
      taskLabel?: string;
    }) =>
      startTimer({
        ...(vars.taskId !== null
          ? { task_id: vars.taskId }
          : { task_label: vars.taskLabel }),
        project_id: vars.projectId ?? undefined,
      }),
    onSuccess: () => {
      setError(null);
      setPaused(null);
      refresh();
    },
    onError: (err) => setError(describeError(err, "Unable to start the timer.")),
  });

  const stop = useMutation({
    mutationFn: stopTimer,
    onSuccess: (done) => {
      setSaved({
        entry: done,
        seconds: carry + (done.duration_seconds ?? 0),
      });

      setPaused(null);
      setCarry(0);
      setError(null);
      refresh();
    },
    onError: (err) => {
      setError(describeError(err, "Unable to stop the timer."));
      refresh();
    },
  });

  const segment = runningEntry
    ? Math.max(
        0,
        Math.floor(
          (now - new Date(runningEntry.started_at).getTime()) / 1000
        )
      )
    : 0;

  const pause = useMutation({
    mutationFn: pauseTimer,
    onSuccess: () => {
      if (!runningEntry) return;

      setPaused({
        taskId: runningEntry.task_id,
        projectId: runningEntry.project_id,
        title:
          runningEntry.task_title ??
          runningEntry.task_label ??
          runningEntry.description ??
          "Untitled task",
        carry: carry + segment,
      });

      setSaved(null);
      setError(null);
      refresh();
    },
    onError: (err) =>
      setError(describeError(err, "Unable to pause the timer.")),
  });

  const resume = useMutation({
    mutationFn: resumeTimer,
    onSuccess: () => {
      if (paused) {
        setCarry(paused.carry);
      }

      setPaused(null);
      setError(null);
      refresh();
    },
    onError: (err) =>
      setError(describeError(err, "Unable to resume the timer.")),
  });

  const elapsed = paused ? paused.carry : carry + segment;
  const isRunning = !!runningEntry;
  const busy =
    start.isPending ||
    stop.isPending ||
    pause.isPending ||
    resume.isPending;

  function handlePlay() {
    setError(null);

    if (paused) {
      resume.mutate();
      return;
    }

    const wanted = taskText.trim();

    if (!wanted) {
      setError("Enter a task name to start the timer.");
      return;
    }

    const task = tasks.data?.find(
      (item) => item.title.trim().toLowerCase() === wanted.toLowerCase()
    );

    setCarry(0);

    start.mutate({
      taskId: task ? Number(task.id) : null,
      projectId: project?.id ?? null,
      taskLabel: task ? undefined : wanted,
    });
  }

  function handlePause() {
    if (!runningEntry || busy) return;

    setError(null);
    pause.mutate();
  }

 function handleStop() {
  setError(null);

  if ((runningEntry || paused) && !busy) {
    stop.mutate();
  } else if (!runningEntry && !paused) {
    setError("No active timer session was found.");
  }
}

  const calendarView =
    pathname === "/time/weekly"
      ? "weekly"
      : pathname === "/time/monthly"
        ? "monthly"
        : null;

  const canStop = isRunning || !!paused;

  return (
    <AsideContext.Provider value={setAside}>
      <div className="fb-v2-timer-page">
        <div className="fb-v2-timer-bar">
          <div className="fb-v2-timer-inputwrap">
            <input
              className="fb-v2-timer-input"
              type="text"
              placeholder="Enter task name..."
              aria-label="Task name"
              value={
                paused
                  ? paused.title
                  : runningEntry
                    ? runningEntry.task_title ??
                      runningEntry.task_label ??
                      runningEntry.description ??
                      taskText
                    : taskText
              }
              readOnly={isRunning || !!paused}
              onChange={(event) => setTaskText(event.target.value)}
              onFocus={() => setPickerOpen(true)}
              onBlur={() =>
                window.setTimeout(() => setPickerOpen(false), 120)
              }
            />

            {pickerOpen && !isRunning && !paused ? (
              <div
                className="fb-v2-timer-picker"
                role="listbox"
                aria-label="Assigned projects"
              >
                {projects.data && projects.data.length > 0 ? (
                  <>
                    <p className="fb-v2-timer-picker-head">
                      ASSIGNED PROJECTS
                    </p>

                    {projects.data.map((item) => (
                      <button
                        key={item.id}
                        type="button"
                        role="option"
                        aria-selected={project?.id === item.id}
                        className="fb-v2-timer-picker-row"
                        onMouseDown={(event) => event.preventDefault()}
                        onClick={() => {
                          setProject(item);
                          setPickerOpen(false);
                        }}
                      >
                        <span>{item.name}</span>
                        <span className="fb-v2-timer-badge">
                          {item.status.toUpperCase()}
                        </span>
                      </button>
                    ))}
                  </>
                ) : (
                  <div className="fb-v2-timer-picker-empty">
                    <p>
                      {projects.isPending
                        ? "Loading projects..."
                        : projects.isError
                          ? "Unable to load your projects"
                          : "No projects assigned to you yet"}
                    </p>

                    {projects.isPending ? null : (
                      <p>
                        {projects.isError
                          ? "You can still enter a task by hand."
                          : "Ask your team lead to add you to a project. You can still enter a task by hand."}
                      </p>
                    )}
                  </div>
                )}

                <button
                  type="button"
                  className="fb-v2-timer-picker-manual"
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => {
                    setPickerOpen(false);
                    setLogOpen(true);
                  }}
                >
                  + Enter task by hand (manual entry)
                </button>
              </div>
            ) : null}
          </div>

          <div
            className="fb-v2-timer-toggle"
            role="group"
            aria-label="Calendar view"
          >
            <Link
              href="/time/weekly"
              className="fb-v2-timer-action"
              aria-current={calendarView === "weekly" ? "page" : undefined}
            >
              Weekly
            </Link>

            <Link
              href="/time/monthly"
              className="fb-v2-timer-action"
              aria-current={calendarView === "monthly" ? "page" : undefined}
            >
              Monthly
            </Link>
          </div>

          <button
            type="button"
            className="fb-v2-timer-ctl fb-v2-timer-action-accent"
            aria-label={paused ? "Resume timer" : "Start timer"}
            disabled={busy || (isRunning && !paused)}
            data-dim={isRunning || !!paused}
            onClick={handlePlay}
          >
            <Play size={10} fill="currentColor" aria-hidden />
          </button>

          <button
            type="button"
            className="fb-v2-timer-ctl"
            aria-label="Pause timer"
            data-paused={!!paused}
            disabled={busy || !isRunning}
            onClick={handlePause}
          >
            <Pause size={10} fill="currentColor" aria-hidden />
          </button>

          <button
            type="button"
            className="fb-v2-timer-ctl"
            aria-label="Stop timer"
            data-stop={canStop}
            disabled={busy || !canStop}
            onClick={handleStop}
          >
            <Square size={11} fill="currentColor" aria-hidden />
          </button>

          <span className="fb-v2-timer-clock">{formatClock(elapsed)}</span>
        </div>

        {error ? (
          <p className="fb-v2-timer-error" role="alert">
            {error}
          </p>
        ) : null}

        <div className="fb-v2-timer-subtabs">
          {SUB_TABS.map((tab) => (
            <Link
              key={tab.href}
              href={tab.href}
              className="fb-v2-timer-subtab"
              aria-current={
                pathname.startsWith(tab.href) ? "page" : undefined
              }
              onClick={(event) => {
                if (
                  tab.href === "/time/history" &&
                  pathname.startsWith(tab.href)
                ) {
                  event.preventDefault();
                  window.dispatchEvent(new Event(HISTORY_TAB_EVENT));
                }
              }}
            >
              {tab.label}
            </Link>
          ))}

          {paused ? (
            <span className="fb-v2-timer-paused">
              PAUSED · press play to resume
            </span>
          ) : null}

          {aside?.text ? (
            <span className="fb-v2-timer-aside">{aside.text}</span>
          ) : null}

          {aside?.pill ? (
            <span className="fb-v2-timer-tab fb-v2-timer-pill">
              {aside.pill}
              <X size={8} aria-hidden />
            </span>
          ) : null}
        </div>

        <DesignScrollbar
          className="fb-v2-timer-scroll"
          viewportClassName="fb-v2-timer-viewport"
        >
          {children}
        </DesignScrollbar>

        {saved ? (
          <StopSaveModal
            entry={saved.entry}
            seconds={saved.seconds}
            onClose={() => {
              setSaved(null);
              setTaskText("");
            }}
          />
        ) : null}

        {logOpen ? (
          <LogTimeModal
            projects={projects.data ?? []}
            onClose={() => setLogOpen(false)}
          />
        ) : null}
      </div>
    </AsideContext.Provider>
  );
}
