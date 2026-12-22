"use client";

import { useMemo, useState } from "react";
import type { KeyboardEvent } from "react";
import { Check, ChevronLeft, ChevronRight, Download, Pencil, Plus, Trash2, X } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CALENDAR_LIMITS,
  calendarKeys,
  createTodo,
  deleteTodo,
  downloadCalendarFeed,
  fetchCalendarEvents,
  fetchTodos,
  updateTodo,
  type CalendarEventApi,
  type CalendarEventType,
  type TodoApi,
  type TodoUpdatePayload,
} from "@/lib/api/calendar";
import { apiErrorMessage } from "@/lib/api/common";
import { EventDetailDialog } from "./EventDetailDialog";
import { EventFormDialog } from "./EventFormDialog";
import { InlineMessage } from "./CalendarModal";
import { eventRowKey, formatTimeRange, typeColor } from "./display";
import { toDateKey } from "./eventForm";

const monthNames = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

type TypeFilter = "all" | CalendarEventType;

const FILTERS: { value: TypeFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "meeting", label: "Meetings" },
  { value: "work", label: "Work" },
  { value: "life", label: "Life" },
];

type Dialog =
  | { kind: "form"; event?: CalendarEventApi }
  | { kind: "detail"; event: CalendarEventApi; notice?: string | null }
  | null;

function formatMonth(date: Date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

const iconButton =
  "shrink-0 cursor-pointer rounded p-1 transition-all duration-200 hover:bg-[var(--fb-v2-accent-subtle)] active:scale-95";

export function CalendarOverview() {
  const queryClient = useQueryClient();
  const today = new Date();

  const [currentMonth, setCurrentMonth] = useState(new Date(today.getFullYear(), today.getMonth(), 1));
  const [selectedDate, setSelectedDate] = useState(toDateKey(today));
  const [filter, setFilter] = useState<TypeFilter>("all");
  const [dialog, setDialog] = useState<Dialog>(null);
  const [feedError, setFeedError] = useState<string | null>(null);

  const [editingTodoId, setEditingTodoId] = useState<number | null>(null);
  const [todoDraft, setTodoDraft] = useState("");
  const [isAddingTodo, setIsAddingTodo] = useState(false);
  const [newTodoDraft, setNewTodoDraft] = useState("");

  const monthKey = formatMonth(currentMonth);
  const eventQuery = { month: monthKey, ...(filter !== "all" ? { eventType: filter } : {}) };

  // GET /api/calendar/events/?month=YYYY-MM[&event_type=] (recurring events come back expanded)
  const eventsQuery = useQuery({
    queryKey: calendarKeys.eventList(eventQuery),
    queryFn: () => fetchCalendarEvents(eventQuery),
  });

  const todosQuery = useQuery({ queryKey: calendarKeys.todos, queryFn: fetchTodos });

  const eventsByDate = useMemo(() => {
    const map = new Map<string, CalendarEventApi[]>();
    for (const event of eventsQuery.data ?? []) {
      const list = map.get(event.date) ?? [];
      list.push(event);
      map.set(event.date, list);
    }
    return map;
  }, [eventsQuery.data]);

  const todos: TodoApi[] = todosQuery.data ?? [];

  // ----- To-Do mutations -----

  const invalidateTodos = () => queryClient.invalidateQueries({ queryKey: calendarKeys.todos });
  const createTodoMutation = useMutation({ mutationFn: (title: string) => createTodo({ title }), onSuccess: invalidateTodos });
  const updateTodoMutation = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: TodoUpdatePayload }) => updateTodo(id, payload),
    onSuccess: invalidateTodos,
  });
  const deleteTodoMutation = useMutation({ mutationFn: deleteTodo, onSuccess: invalidateTodos });
  const todoMutationError = [createTodoMutation, updateTodoMutation, deleteTodoMutation].find((m) => m.isError)?.error;

  const feedMutation = useMutation({
    mutationFn: () => {
      const last = new Date(currentMonth.getFullYear(), currentMonth.getMonth() + 1, 0);
      return downloadCalendarFeed({ from: toDateKey(currentMonth), to: toDateKey(last) });
    },
    onMutate: () => setFeedError(null),
    onError: (error) => setFeedError(apiErrorMessage(error, "Could not export the calendar.")),
  });

  // ----- Calendar calculations -----

  const year = currentMonth.getFullYear();
  const month = currentMonth.getMonth();
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const firstDay = new Date(year, month, 1).getDay();

  const calendarCells = useMemo(() => {
    const cells: (number | null)[] = [
      ...Array<null>(firstDay).fill(null),
      ...Array.from({ length: daysInMonth }, (_, index) => index + 1),
    ];
    while (cells.length < 35 || cells.length % 7 !== 0) cells.push(null);
    return cells;
  }, [firstDay, daysInMonth]);

  function changeMonth(direction: number) {
    setCurrentMonth(new Date(year, month + direction, 1));
  }

  // ----- To-Do functions -----

  function toggleTodo(todo: TodoApi) {
    updateTodoMutation.mutate({ id: todo.id, payload: { completed: !todo.completed } });
  }

  function saveTodoEdit(id: number) {
    const title = todoDraft.trim();
    if (!title) {
      cancelTodoEdit();
      return;
    }
    const original = todos.find((todo) => todo.id === id);
    if (original && original.title !== title) updateTodoMutation.mutate({ id, payload: { title } });
    cancelTodoEdit();
  }

  function cancelTodoEdit() {
    setEditingTodoId(null);
    setTodoDraft("");
  }

  function handleTodoKeyDown(event: KeyboardEvent<HTMLInputElement>, id: number) {
    if (event.key === "Enter") {
      event.preventDefault();
      saveTodoEdit(id);
    }
    if (event.key === "Escape") {
      event.preventDefault();
      cancelTodoEdit();
    }
  }

  function saveNewTodo() {
    const title = newTodoDraft.trim();
    setIsAddingTodo(false);
    setNewTodoDraft("");
    if (title) createTodoMutation.mutate(title);
  }

  function cancelNewTodo() {
    setIsAddingTodo(false);
    setNewTodoDraft("");
  }

  function handleNewTodoKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter") {
      event.preventDefault();
      saveNewTodo();
    }
    if (event.key === "Escape") {
      event.preventDefault();
      cancelNewTodo();
    }
  }

  function handleEventKeyDown(event: KeyboardEvent<HTMLSpanElement>, calendarEvent: CalendarEventApi) {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      event.stopPropagation();
      setDialog({ kind: "detail", event: calendarEvent });
    }
  }

  function handleSaved(saved: CalendarEventApi) {
    setSelectedDate(saved.date);
    const [savedYear, savedMonth] = saved.date.split("-").map(Number);
    if (savedYear && savedMonth) setCurrentMonth(new Date(savedYear, savedMonth - 1, 1));
    setDialog(
      saved.conferencing_error
        ? { kind: "detail", event: saved, notice: `Saved, but the video call wasn't set up: ${saved.conferencing_error}` }
        : null
    );
  }

  const selectedEvents = eventsByDate.get(selectedDate) ?? [];

  return (
    <div className="flex h-full min-h-[560px] flex-col gap-4" style={{ color: "var(--fb-v2-text)" }}>
      {/* Calendar heading */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4" style={{ borderColor: "var(--fb-v2-border)" }}>
        <p className="text-sm" style={{ color: "var(--fb-v2-text-muted)" }}>
          View and manage your schedule
        </p>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => feedMutation.mutate()}
            disabled={feedMutation.isPending}
            className="flex cursor-pointer items-center gap-2 rounded-md border px-3 py-2 text-xs font-semibold transition-all duration-200 hover:bg-[var(--fb-v2-accent-subtle)] active:scale-95 disabled:opacity-60"
            style={{ borderColor: "var(--fb-v2-border)" }}
          >
            <Download size={14} />
            {feedMutation.isPending ? "Exporting..." : "Export month (.ics)"}
          </button>
          <button
            type="button"
            onClick={() => setDialog({ kind: "form" })}
            className="flex cursor-pointer items-center gap-2 rounded-md px-4 py-2 text-xs font-semibold transition-all duration-200 hover:bg-[var(--fb-v2-accent-hover)] active:scale-95"
            style={{ background: "var(--fb-v2-accent)", color: "var(--fb-v2-on-accent)" }}
          >
            <Plus size={15} />
            New Event
          </button>
        </div>
      </div>
      {feedError && <InlineMessage tone="error">{feedError}</InlineMessage>}

      {/* Calendar and To-Do */}
      <div className="grid min-h-0 flex-1 grid-cols-1 gap-2 lg:grid-cols-[minmax(0,1.65fr)_minmax(190px,0.8fr)]">
        {/* Monthly calendar */}
        <section
          className="flex min-h-[480px] min-w-0 flex-col rounded-lg border p-3"
          style={{ background: "var(--fb-v2-surface)", borderColor: "var(--fb-v2-border)" }}
        >
          <div className="mb-3 flex items-center justify-between">
            <button
              type="button"
              onClick={() => changeMonth(-1)}
              aria-label="Previous month"
              className="cursor-pointer rounded-md border p-2 transition-all duration-200 hover:border-[var(--fb-v2-accent)] active:scale-95"
              style={{ borderColor: "var(--fb-v2-border)" }}
            >
              <ChevronLeft size={17} />
            </button>
            <h2 className="text-sm font-semibold">
              {monthNames[month]} {year}
            </h2>
            <button
              type="button"
              onClick={() => changeMonth(1)}
              aria-label="Next month"
              className="cursor-pointer rounded-md border p-2 transition-all duration-200 hover:border-[var(--fb-v2-accent)] active:scale-95"
              style={{ borderColor: "var(--fb-v2-border)" }}
            >
              <ChevronRight size={17} />
            </button>
          </div>

          {/* Type filter tabs */}
          <div className="mb-3 flex gap-2" role="group" aria-label="Filter events by type">
            {FILTERS.map((option) => {
              const active = filter === option.value;
              const color = option.value === "all" ? "var(--fb-v2-accent)" : typeColor(option.value);
              return (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setFilter(option.value)}
                  className="flex-1 cursor-pointer rounded-md border px-3 py-2 text-xs font-semibold transition-all"
                  style={{
                    background: active ? color : "var(--fb-v2-surface-raised)",
                    color: active ? "var(--fb-v2-on-accent)" : "var(--fb-v2-text)",
                    borderColor: active ? color : "var(--fb-v2-border)",
                  }}
                >
                  {option.label}
                </button>
              );
            })}
          </div>

          <div className="mb-2 grid grid-cols-7 gap-[3px]">
            {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((day) => (
              <div key={day} className="py-1 text-center text-[11px] font-semibold" style={{ color: "var(--fb-v2-text-muted)" }}>
                {day}
              </div>
            ))}
          </div>

          <div
            className="grid flex-1 grid-cols-7 gap-[3px]"
            style={{ gridTemplateRows: `repeat(${calendarCells.length / 7}, minmax(55px, 1fr))` }}
          >
            {calendarCells.map((day, index) => {
              const dateKey = day ? toDateKey(new Date(year, month, day)) : "";
              const dayEvents = day ? eventsByDate.get(dateKey) ?? [] : [];
              const isSelected = dateKey === selectedDate;
              return (
                <button
                  key={index}
                  type="button"
                  disabled={!day}
                  onClick={() => day && setSelectedDate(dateKey)}
                  aria-label={day ? `${monthNames[month]} ${day}, ${dayEvents.length} events` : undefined}
                  className="relative flex min-h-[55px] min-w-0 flex-col items-start overflow-hidden rounded-md border p-1.5 text-left transition-all duration-200 hover:border-[var(--fb-v2-accent)]"
                  style={{
                    background: isSelected ? "var(--fb-v2-accent-subtle)" : "var(--fb-v2-surface-raised)",
                    borderColor: isSelected ? "var(--fb-v2-accent)" : "var(--fb-v2-border)",
                    color: "var(--fb-v2-text)",
                  }}
                >
                  {day && (
                    <>
                      <span className="text-[10px]">{day}</span>
                      {dayEvents.slice(0, 3).map((calendarEvent) => (
                        <span
                          key={eventRowKey(calendarEvent)}
                          role="button"
                          tabIndex={0}
                          title={`${calendarEvent.title} — click for details`}
                          onClick={(clickEvent) => {
                            clickEvent.stopPropagation();
                            setDialog({ kind: "detail", event: calendarEvent });
                          }}
                          onKeyDown={(keyboardEvent) => handleEventKeyDown(keyboardEvent, calendarEvent)}
                          className="mt-1 w-full cursor-pointer rounded px-1 py-1 text-[10px] transition-all duration-200 hover:brightness-110"
                          style={{
                            background: typeColor(calendarEvent.event_type),
                            color: "var(--fb-v2-on-accent)",
                            opacity: calendarEvent.my_response === "declined" ? 0.5 : 1,
                          }}
                        >
                          <span className="block truncate font-semibold">{calendarEvent.title}</span>
                          <span className="mt-0.5 block truncate text-[9px] opacity-80">{formatTimeRange(calendarEvent)}</span>
                        </span>
                      ))}
                      {dayEvents.length > 3 && (
                        <span className="mt-0.5 text-[9px]" style={{ color: "var(--fb-v2-text-muted)" }}>
                          +{dayEvents.length - 3} more
                        </span>
                      )}
                    </>
                  )}
                </button>
              );
            })}
          </div>

          {eventsQuery.isLoading && (
            <p className="mt-2 text-center text-xs" style={{ color: "var(--fb-v2-text-subtle)" }}>
              Loading events...
            </p>
          )}
          {eventsQuery.isError && (
            <div className="mt-2 flex items-center justify-center gap-2 text-xs" style={{ color: "var(--fb-v2-error)" }}>
              <span role="alert">{apiErrorMessage(eventsQuery.error, "Could not load calendar events.")}</span>
              <button type="button" onClick={() => void eventsQuery.refetch()} className="cursor-pointer underline">
                Retry
              </button>
            </div>
          )}
          {eventsQuery.isSuccess && eventsQuery.data.length === 0 && (
            <p className="mt-2 text-center text-xs" style={{ color: "var(--fb-v2-text-subtle)" }}>
              Nothing scheduled this month.
            </p>
          )}

          {/* Selected day agenda */}
          {selectedEvents.length > 0 && (
            <ul className="mt-3 space-y-1" aria-label="Events on the selected day">
              {selectedEvents.map((calendarEvent) => (
                <li key={eventRowKey(calendarEvent)}>
                  <button
                    type="button"
                    onClick={() => setDialog({ kind: "detail", event: calendarEvent })}
                    className="flex w-full cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-left text-xs transition-colors hover:bg-[var(--fb-v2-accent-subtle)]"
                  >
                    <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: typeColor(calendarEvent.event_type) }} />
                    <span className="min-w-0 flex-1 truncate font-semibold">{calendarEvent.title}</span>
                    <span style={{ color: "var(--fb-v2-text-muted)" }}>{formatTimeRange(calendarEvent)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}

          <div className="mt-3 flex items-center justify-center gap-4 text-[10px]" style={{ color: "var(--fb-v2-text-subtle)" }}>
            {FILTERS.filter((option) => option.value !== "all").map((option) => (
              <span key={option.value} className="flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full" style={{ background: typeColor(option.value as CalendarEventType) }} />
                {option.label}
              </span>
            ))}
          </div>
        </section>

        {/* To-Do panel */}
        <section
          className="flex min-h-[480px] min-w-0 flex-col overflow-hidden rounded-lg border"
          style={{ background: "var(--fb-v2-surface)", borderColor: "var(--fb-v2-border)" }}
        >
          <div className="flex items-center justify-between border-b px-3 py-3" style={{ borderColor: "var(--fb-v2-border)" }}>
            <h2 className="text-sm font-semibold">To-Do</h2>
            <button
              type="button"
              aria-label="Add to-do"
              onClick={() => {
                setEditingTodoId(null);
                setIsAddingTodo(true);
                setNewTodoDraft("");
              }}
              className="flex h-6 w-6 cursor-pointer items-center justify-center rounded-full transition-all duration-200 hover:scale-110 active:scale-95"
              style={{ background: "var(--fb-v2-accent)", color: "var(--fb-v2-on-accent)" }}
            >
              <Plus size={15} />
            </button>
          </div>

          <div className="flex-1">
            {todoMutationError !== undefined && (
              <div className="px-3 pt-3">
                <InlineMessage tone="error">{apiErrorMessage(todoMutationError)}</InlineMessage>
              </div>
            )}
            {todosQuery.isLoading && (
              <p className="px-3 py-6 text-center text-xs" style={{ color: "var(--fb-v2-text-subtle)" }}>
                Loading tasks...
              </p>
            )}
            {todosQuery.isError && (
              <p role="alert" className="px-3 py-6 text-center text-xs" style={{ color: "var(--fb-v2-error)" }}>
                {apiErrorMessage(todosQuery.error, "Could not load tasks. Please try again.")}
              </p>
            )}

            {todos.map((todo) => (
              <div
                key={todo.id}
                className="flex items-center gap-2 border-b px-3 py-3 transition-colors duration-200 hover:bg-[var(--fb-v2-accent-subtle)]"
                style={{ borderColor: "var(--fb-v2-border)" }}
              >
                <input
                  type="checkbox"
                  checked={todo.completed}
                  onChange={() => toggleTodo(todo)}
                  aria-label={`Mark ${todo.title || "task"} as completed`}
                  className="mt-0.5 h-4 w-4 shrink-0 cursor-pointer accent-[var(--fb-v2-accent)]"
                />
                {editingTodoId === todo.id ? (
                  <input
                    autoFocus
                    value={todoDraft}
                    maxLength={CALENDAR_LIMITS.todoTitle}
                    onChange={(event) => setTodoDraft(event.target.value)}
                    onKeyDown={(event) => handleTodoKeyDown(event, todo.id)}
                    onBlur={() => saveTodoEdit(todo.id)}
                    placeholder="Enter task name"
                    aria-label="Edit task name"
                    className="fb-v2-input min-w-0 flex-1 !px-2 !py-1 !text-xs"
                  />
                ) : (
                  <span className={`min-w-0 flex-1 break-words text-left text-[12px] ${todo.completed ? "line-through opacity-50" : ""}`}>
                    {todo.title}
                  </span>
                )}
                {editingTodoId !== todo.id && (
                  <button
                    type="button"
                    onClick={() => {
                      setEditingTodoId(todo.id);
                      setTodoDraft(todo.title);
                    }}
                    aria-label="Edit task"
                    title="Edit task"
                    className={iconButton}
                    style={{ color: "var(--fb-v2-text-subtle)" }}
                  >
                    <Pencil size={13} />
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => {
                    deleteTodoMutation.mutate(todo.id);
                    if (editingTodoId === todo.id) cancelTodoEdit();
                  }}
                  aria-label="Delete task"
                  title="Delete task"
                  className={iconButton}
                  style={{ color: "var(--fb-v2-text-subtle)" }}
                >
                  <Trash2 size={13} />
                </button>
              </div>
            ))}

            {isAddingTodo && (
              <div className="flex items-center gap-2 border-b px-3 py-3" style={{ borderColor: "var(--fb-v2-border)" }}>
                <input type="checkbox" disabled aria-hidden className="mt-0.5 h-4 w-4 shrink-0 opacity-30" />
                <input
                  autoFocus
                  value={newTodoDraft}
                  maxLength={CALENDAR_LIMITS.todoTitle}
                  onChange={(event) => setNewTodoDraft(event.target.value)}
                  onKeyDown={handleNewTodoKeyDown}
                  placeholder="Enter task name"
                  aria-label="New task name"
                  className="fb-v2-input min-w-0 flex-1 !px-2 !py-1 !text-xs"
                />
                <button type="button" onClick={saveNewTodo} aria-label="Save new task" title="Save" className={iconButton}>
                  <Check size={14} />
                </button>
                <button type="button" onClick={cancelNewTodo} aria-label="Cancel new task" title="Cancel" className={iconButton}>
                  <X size={14} />
                </button>
              </div>
            )}

            {todosQuery.isSuccess && todos.length === 0 && !isAddingTodo && (
              <p className="px-3 py-6 text-center text-xs" style={{ color: "var(--fb-v2-text-subtle)" }}>
                No tasks yet. Click + to add a task.
              </p>
            )}
          </div>
        </section>
      </div>

      {dialog?.kind === "form" && (
        <EventFormDialog
          event={dialog.event}
          defaultDate={selectedDate}
          defaultType={filter === "all" ? "meeting" : filter}
          onClose={() => setDialog(null)}
          onSaved={handleSaved}
        />
      )}
      {dialog?.kind === "detail" && (
        <EventDetailDialog
          event={dialog.event}
          notice={dialog.notice}
          onClose={() => setDialog(null)}
          onEdit={(event) => setDialog({ kind: "form", event })}
        />
      )}
    </div>
  );
}
