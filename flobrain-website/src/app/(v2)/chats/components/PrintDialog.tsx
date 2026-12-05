"use client";

import { ShellImage } from "@/components/v2/ShellImage";
import {
  forwardRef,
  useEffect,
  useId,
  useImperativeHandle,
  useRef,
  useState,
  type FormEvent,
} from "react";

type Conversation = "group" | "direct";
type PrintFormat = "pdf" | "printer";

export type PrintDialogHandle = {
  open: (conversation: Conversation) => void;
};

type PrintDialogProps = {
  onOpenChange?: (open: boolean) => void;
  onPrint?: (format: PrintFormat) => void;
};

const DATES = ["04-1-2026", "04-5-2026", "04-6-2026"] as const;

const INCLUDE = [
  { id: "timestamps", label: "Timestamps" },
  { id: "participants", label: "Participant list" },
  { id: "attachments", label: "Attachments" },
] as const;

function pointerOutside(event: PointerEvent, dialog: HTMLDialogElement) {
  const rect = dialog.getBoundingClientRect();
  return (
    event.clientX < rect.left ||
    event.clientX > rect.right ||
    event.clientY < rect.top ||
    event.clientY > rect.bottom
  );
}

export const PrintDialog = forwardRef<PrintDialogHandle, PrintDialogProps>(function PrintDialog(
  { onOpenChange, onPrint },
  ref
) {
  const titleId = useId();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const printRef = useRef(onPrint);
  const [conversation, setConversation] = useState<Conversation>("group");
  const [startDate, setStartDate] = useState<(typeof DATES)[number]>("04-1-2026");
  const [endDate, setEndDate] = useState<(typeof DATES)[number]>("04-6-2026");
  const [included, setIncluded] = useState<string[]>(["timestamps", "participants"]);
  const [format, setFormat] = useState<PrintFormat>("pdf");

  useEffect(() => {
    printRef.current = onPrint;
  }, [onPrint]);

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

  function open(next: Conversation) {
    setConversation(next);
    setStartDate("04-1-2026");
    setEndDate("04-6-2026");
    setIncluded(["timestamps", "participants"]);
    setFormat("pdf");
    const dialog = dialogRef.current;
    if (!dialog) return;
    dialog.showModal();
    dialog.querySelector<HTMLSelectElement>("select")?.focus();
    onOpenChange?.(true);
  }

  useImperativeHandle(ref, () => ({ open }));

  function closeDialog() {
    const dialog = dialogRef.current;
    if (dialog?.open) dialog.close();
  }

  function toggleInclude(id: string) {
    setIncluded((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id]
    );
  }

  function onDialogClose() {
    const dialog = dialogRef.current;
    const value = dialog?.returnValue ?? "";
    if (dialog) dialog.returnValue = "";
    onOpenChange?.(false);
    if (value === "print") {
      printRef.current?.(format);
      window.print();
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
      id="fb-chat-print"
      className="fb-v2-chat-print"
      aria-labelledby={titleId}
      closedby="any"
      onClose={onDialogClose}
    >
      <div className="fb-v2-chat-print-head">
        <div>
          <h1 id={titleId} className="fb-v2-chat-print-title">
            Print Conversation
          </h1>
          <p className="fb-v2-chat-print-intro">Choose what to include in the printout.</p>
        </div>
        <button
          type="button"
          className="fb-v2-chat-print-close"
          aria-label="Close"
          ref={(node) => {
            node?.setAttribute("command", "close");
            node?.setAttribute("commandfor", "fb-chat-print");
          }}
          onClick={() => {
            if ("commandForElement" in HTMLButtonElement.prototype) return;
            closeDialog();
          }}
        >
          <ShellImage src="/v2/chat/print/close.svg" width={11.6} height={12.0584} alt="" />
        </button>
      </div>

      <div className="fb-v2-chat-print-rule" role="separator" />

      <label className="fb-v2-chat-print-field">
        <span className="fb-v2-chat-print-label">Conversation</span>
        <span className="fb-v2-chat-print-select">
          <select value={conversation} onChange={(event) => setConversation(event.target.value as Conversation)}>
            <option value="group">Welcome - group chat</option>
            <option value="direct">Claudia C. Lopez</option>
          </select>
          <ShellImage
            className="fb-v2-chat-print-chevron"
            src="/v2/chat/print/chevron.svg"
            width={11.6}
            height={6.82919}
            alt=""
          />
        </span>
      </label>

      <fieldset className="fb-v2-chat-print-group">
        <legend>Date range</legend>
        <div className="fb-v2-chat-print-dates">
          <label className="fb-v2-chat-print-select is-date">
            <span className="sr-only">Start date</span>
            <select value={startDate} onChange={(event) => setStartDate(event.target.value as (typeof DATES)[number])}>
              {DATES.map((date) => (
                <option key={date} value={date}>
                  {date}
                </option>
              ))}
            </select>
            <ShellImage
              className="fb-v2-chat-print-chevron"
              src="/v2/chat/print/chevron.svg"
              width={11.6}
              height={6.82919}
              alt=""
            />
          </label>
          <label className="fb-v2-chat-print-select is-date">
            <span className="sr-only">End date</span>
            <select value={endDate} onChange={(event) => setEndDate(event.target.value as (typeof DATES)[number])}>
              {DATES.map((date) => (
                <option key={date} value={date}>
                  {date}
                </option>
              ))}
            </select>
            <ShellImage
              className="fb-v2-chat-print-chevron"
              src="/v2/chat/print/chevron.svg"
              width={11.6}
              height={6.82919}
              alt=""
            />
          </label>
        </div>
      </fieldset>

      <div className="fb-v2-chat-print-options">
        <fieldset className="fb-v2-chat-print-group">
          <legend>Include</legend>
          <div className="fb-v2-chat-print-choices">
            {INCLUDE.map((item) => {
              const checked = included.includes(item.id);
              return (
                <label key={item.id} className="fb-v2-chat-print-choice">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleInclude(item.id)}
                  />
                  <span className="fb-v2-chat-print-mark" aria-hidden="true">
                    <ShellImage
                      src={
                        checked
                          ? "/v2/chat/print/checkbox-checked.svg"
                          : "/v2/chat/print/checkbox-idle.svg"
                      }
                      width={checked ? 18 : 19.4}
                      height={checked ? 18.8251 : 20.2251}
                      alt=""
                    />
                    {checked ? (
                      <ShellImage
                        className="fb-v2-chat-print-tick"
                        src="/v2/chat/print/check.svg"
                        width={13}
                        height={10.3667}
                        alt=""
                      />
                    ) : null}
                  </span>
                  {item.label}
                </label>
              );
            })}
          </div>
        </fieldset>

        <fieldset className="fb-v2-chat-print-group">
          <legend>Format</legend>
          <div className="fb-v2-chat-print-choices">
            {(
              [
                { id: "pdf", label: "PDF" },
                { id: "printer", label: "Send to printer" },
              ] as const
            ).map((item) => {
              const checked = format === item.id;
              return (
                <label key={item.id} className="fb-v2-chat-print-choice">
                  <input
                    type="radio"
                    name="print-format"
                    value={item.id}
                    checked={checked}
                    onChange={() => setFormat(item.id)}
                  />
                  <span className="fb-v2-chat-print-mark" aria-hidden="true">
                    <ShellImage
                      src={
                        checked
                          ? "/v2/chat/print/radio-selected.svg"
                          : "/v2/chat/print/radio-idle.svg"
                      }
                      width={checked ? 18 : 19.4}
                      height={checked ? 18.8251 : 20.2251}
                      alt=""
                    />
                    {checked ? (
                      <ShellImage
                        className="fb-v2-chat-print-dot"
                        src="/v2/chat/print/radio-dot.svg"
                        width={7}
                        height={7.32087}
                        alt=""
                      />
                    ) : null}
                  </span>
                  {item.label}
                </label>
              );
            })}
          </div>
        </fieldset>
      </div>

      <p className="fb-v2-chat-print-summary">42 messages, 6 pages</p>

      <div className="fb-v2-chat-print-rule" role="separator" />

      <form method="dialog" className="fb-v2-chat-print-actions" onSubmit={onFooter}>
        <button type="submit" value="cancel" className="fb-v2-chat-print-cancel">
          Cancel
        </button>
        <button type="submit" value="print" className="fb-v2-chat-print-go">
          Print
        </button>
      </form>
    </dialog>
  );
});
