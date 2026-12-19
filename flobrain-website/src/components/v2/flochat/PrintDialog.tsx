"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { useMutation } from "@tanstack/react-query";
import { X } from "lucide-react";
import { useEffect, useId, useState, type FormEvent } from "react";
import { createPortal } from "react-dom";
import {
  CHAT_TRANSCRIPT_MAX_MESSAGES,
  fetchChatTranscript,
  formatChatTranscript,
  transcriptFileName,
} from "@/lib/api/chat";
import { apiErrorMessage } from "@/lib/api/common";

type Output = "print" | "download";
type IncludeKey = "timestamps" | "participants" | "attachments";

const INCLUDE: { id: IncludeKey; label: string }[] = [
  { id: "timestamps", label: "Timestamps" },
  { id: "participants", label: "Participant list" },
  { id: "attachments", label: "Attachment names" },
];

const DAY_MS = 86_400_000;

/** YYYY-MM-DD in UTC (the server filters by UTC days). */
export function isoDay(date: Date): string {
  return date.toISOString().slice(0, 10);
}

/** Returns an error message for the range, or null when it is usable. */
export function validateRange(from: string, to: string): string | null {
  const day = /^\d{4}-\d{2}-\d{2}$/;
  if (!day.test(from) || !day.test(to)) return "Choose a start and an end date.";
  if (Number.isNaN(Date.parse(from)) || Number.isNaN(Date.parse(to))) return "Choose valid dates.";
  if (from > to) return "The end date must be on or after the start date.";
  return null;
}

export type PrintDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  roomId: number;
  roomTitle: string;
  participants: string[];
  /** For tests. */
  now?: () => Date;
};

export function PrintDialog({ open, onOpenChange, roomId, roomTitle, participants, now }: PrintDialogProps) {
  // Lives outside the dialog so it survives the dialog closing before printing.
  const [printText, setPrintText] = useState<string | null>(null);

  useEffect(() => {
    if (printText === null) return;
    const done = () => setPrintText(null);
    window.addEventListener("afterprint", done);
    // Let the print view paint first.
    const handle = window.setTimeout(() => window.print(), 0);
    return () => {
      window.clearTimeout(handle);
      window.removeEventListener("afterprint", done);
    };
  }, [printText]);

  return (
    <>
      <Dialog.Root open={open} onOpenChange={onOpenChange}>
        <Dialog.Portal>
          <Dialog.Overlay className="fb-flochat-overlay" />
          <Dialog.Content className="fb-flochat-dialog fb-flochat-print" aria-describedby={undefined}>
            {open ? (
              <PrintBody
                roomId={roomId}
                roomTitle={roomTitle}
                participants={participants}
                now={now}
                onCancel={() => onOpenChange(false)}
                onPrint={(text) => {
                  onOpenChange(false);
                  setPrintText(text);
                }}
              />
            ) : null}
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
      {printText !== null && typeof document !== "undefined"
        ? createPortal(
            // Plain text in a text node: message content is never parsed as HTML.
            <pre className="fb-flochat-print-view" data-testid="chat-print-view">
              {printText}
            </pre>,
            document.body
          )
        : null}
    </>
  );
}

function downloadText(text: string, name: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
  try {
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.rel = "noopener";
    document.body.appendChild(link);
    link.click();
    link.remove();
  } finally {
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}

function PrintBody({
  roomId,
  roomTitle,
  participants,
  now = () => new Date(),
  onCancel,
  onPrint,
}: Omit<PrintDialogProps, "open" | "onOpenChange"> & { onCancel: () => void; onPrint: (text: string) => void }) {
  const fromId = useId();
  const toId = useId();
  const [today] = useState(() => now());
  const [from, setFrom] = useState(() => isoDay(new Date(today.getTime() - 6 * DAY_MS)));
  const [to, setTo] = useState(() => isoDay(today));
  const [included, setIncluded] = useState<IncludeKey[]>(["timestamps", "participants", "attachments"]);
  const [output, setOutput] = useState<Output>("print");
  const [summary, setSummary] = useState<string | null>(null);

  const rangeError = validateRange(from, to);

  const run = useMutation({
    mutationFn: async (mode: Output) => {
      const transcript = await fetchChatTranscript(roomId, { from, to });
      const text = formatChatTranscript(transcript.messages, {
        title: roomTitle,
        from,
        to,
        truncated: transcript.truncated,
        timestamps: included.includes("timestamps"),
        attachments: included.includes("attachments"),
        participants: included.includes("participants") ? participants : undefined,
      });
      return { mode, text, count: transcript.messages.length, truncated: transcript.truncated };
    },
    onSuccess: ({ mode, text, count, truncated }) => {
      if (mode === "download") {
        downloadText(text, transcriptFileName(roomTitle, from, to));
        setSummary(
          truncated
            ? `Downloaded the newest ${count} messages. Choose a shorter range for the rest.`
            : `Downloaded ${count} ${count === 1 ? "message" : "messages"}.`
        );
        return;
      }
      onPrint(text);
    },
  });

  function toggle(id: IncludeKey) {
    setIncluded((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]));
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (rangeError || run.isPending) return;
    setSummary(null);
    run.mutate(output);
  }

  const status = run.isPending
    ? "Collecting messages…"
    : run.isError
      ? null
      : (summary ?? `Up to ${CHAT_TRANSCRIPT_MAX_MESSAGES.toLocaleString()} messages, plain text. Dates are UTC days.`);

  return (
    <form className="fb-flochat-print-form" onSubmit={onSubmit} noValidate>
      <div className="fb-v2-chat-print-head">
        <div>
          <Dialog.Title className="fb-v2-chat-print-title">Print or export</Dialog.Title>
          <p className="fb-v2-chat-print-intro">Choose what to include from {roomTitle || "this conversation"}.</p>
        </div>
        <button type="button" className="fb-flochat-icon-btn" aria-label="Close" onClick={onCancel}>
          <X size={14} aria-hidden="true" />
        </button>
      </div>

      <div className="fb-flochat-print-rule" role="separator" />

      <fieldset className="fb-v2-chat-print-group">
        <legend>Date range</legend>
        <div className="fb-v2-chat-print-dates">
          <label className="fb-v2-chat-print-select is-date" htmlFor={fromId}>
            <span className="sr-only">Start date</span>
            <input
              id={fromId}
              type="date"
              value={from}
              max={to || undefined}
              required
              onChange={(event) => setFrom(event.target.value)}
            />
          </label>
          <label className="fb-v2-chat-print-select is-date" htmlFor={toId}>
            <span className="sr-only">End date</span>
            <input
              id={toId}
              type="date"
              value={to}
              min={from || undefined}
              required
              onChange={(event) => setTo(event.target.value)}
            />
          </label>
        </div>
        {rangeError ? (
          <p className="fb-flochat-error" role="alert">
            {rangeError}
          </p>
        ) : null}
      </fieldset>

      <div className="fb-v2-chat-print-options">
        <fieldset className="fb-v2-chat-print-group">
          <legend>Include</legend>
          <div className="fb-v2-chat-print-choices">
            {INCLUDE.map((item) => (
              <label key={item.id} className="fb-flochat-print-choice">
                <input type="checkbox" checked={included.includes(item.id)} onChange={() => toggle(item.id)} />
                {item.label}
              </label>
            ))}
          </div>
        </fieldset>

        <fieldset className="fb-v2-chat-print-group">
          <legend>Format</legend>
          <div className="fb-v2-chat-print-choices">
            {(
              [
                { id: "print", label: "Send to printer" },
                { id: "download", label: "Download .txt" },
              ] as const
            ).map((item) => (
              <label key={item.id} className="fb-flochat-print-choice">
                <input
                  type="radio"
                  name="chat-print-output"
                  value={item.id}
                  checked={output === item.id}
                  onChange={() => setOutput(item.id)}
                />
                {item.label}
              </label>
            ))}
          </div>
        </fieldset>
      </div>

      {run.isError ? (
        <p className="fb-flochat-error" role="alert">
          {apiErrorMessage(run.error, "Could not collect the messages.")}
        </p>
      ) : (
        <p className="fb-v2-chat-print-summary" role="status">
          {status}
        </p>
      )}

      <div className="fb-flochat-print-rule" role="separator" />

      <div className="fb-v2-chat-print-actions">
        <button type="button" className="fb-v2-chat-print-cancel" onClick={onCancel}>
          Cancel
        </button>
        <button type="submit" className="fb-v2-chat-print-go" disabled={Boolean(rangeError) || run.isPending}>
          {run.isPending ? "Working…" : output === "print" ? "Print" : "Download"}
        </button>
      </div>
    </form>
  );
}
