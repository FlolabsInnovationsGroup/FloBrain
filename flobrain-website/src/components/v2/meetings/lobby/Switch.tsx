"use client";

import { useId } from "react";

/** On/off switch with its label. A native button with role="switch", so Space and Enter work. */
export function Switch({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  const labelId = useId();

  return (
    <div className="fb-meeting-lobby-switch-row">
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-labelledby={labelId}
        className="fb-meeting-lobby-switch"
        onClick={() => onChange(!checked)}
      >
        <span className="fb-meeting-lobby-switch-thumb" aria-hidden="true" />
      </button>
      <span id={labelId} className="fb-meeting-lobby-switch-label">
        {label}
      </span>
    </div>
  );
}
