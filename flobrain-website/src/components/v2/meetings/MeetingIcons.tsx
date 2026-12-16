import type { SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement> & {
  size?: number;
};

function baseProps({ size = 16, ...props }: IconProps) {
  return {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    xmlns: "http://www.w3.org/2000/svg",
    "aria-hidden": true,
    focusable: "false" as const,
    ...props,
  };
}

/** Outlined head-and-shoulders used on tiles, waiting avatar and empty stage. */
export function PersonOutlineIcon({
  size = 24,
  strokeWidth = 1.8,
  ...props
}: IconProps & { strokeWidth?: number }) {
  return (
    <svg {...baseProps({ size, ...props })}>
      <circle cx="12" cy="7.5" r="4.2" stroke="currentColor" strokeWidth={strokeWidth} />
      <path
        d="M4.4 21c.5-5.4 3.4-8.2 7.6-8.2s7.1 2.8 7.6 8.2"
        stroke="currentColor"
        strokeWidth={strokeWidth}
        strokeLinecap="round"
      />
    </svg>
  );
}

export function MicIcon({ size = 16, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props })}>
      <rect x="9" y="3" width="6" height="11" rx="3" fill="currentColor" />
      <path
        d="M5.8 11.2a6.2 6.2 0 0 0 12.4 0M12 17.4V21M8.8 21h6.4"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function MutedMicIcon({ size = 16, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props })}>
      <rect x="9" y="3" width="6" height="11" rx="3" fill="currentColor" />
      <path
        d="M5.8 11.2a6.2 6.2 0 0 0 12.4 0M12 17.4V21M8.8 21h6.4M4 4l16 16"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function VideoIcon({ size = 16, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props })}>
      <rect x="3" y="7" width="12" height="10" rx="2.4" stroke="currentColor" strokeWidth="1.8" />
      <path
        d="M15 11.2 20.4 8v8L15 12.8"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function CalendarIcon({ size = 10, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props })}>
      <rect x="3.5" y="5" width="17" height="15.5" rx="3" stroke="currentColor" strokeWidth="2" />
      <path
        d="M3.5 9.5h17M8 3v4M16 3v4"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function LinkIcon({ size = 10, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props })}>
      <path
        d="M10.2 13.8a4 4 0 0 0 5.7 0l2.7-2.7a4 4 0 0 0-5.7-5.7l-1.4 1.4M13.8 10.2a4 4 0 0 0-5.7 0l-2.7 2.7a4 4 0 0 0 5.7 5.7l1.4-1.4"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function PlusIcon({ size = 12, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props })}>
      <path d="M12 5v14M5 12h14" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
    </svg>
  );
}

export function ChevronUpIcon({ size = 14, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props })}>
      <path
        d="m5.5 14.5 6.5-6 6.5 6"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function RecordStatusIcon({ size = 20, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props, viewBox: "0 0 20 20" })}>
      <circle cx="10" cy="10" r="10" fill="#ffffff" />
      <ellipse cx="10" cy="10" rx="6" ry="4" fill="#ff4949" />
    </svg>
  );
}

export function WaitingStatusIcon({ size = 20, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props, viewBox: "0 0 20 20" })}>
      <circle cx="10" cy="10" r="10" fill="#ffffff" />
      <circle cx="10" cy="10" r="4.5" fill="#f2b84b" />
    </svg>
  );
}

export function ScreenShareIcon({ size = 18, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props })}>
      <rect x="4" y="4" width="16" height="16" rx="3.5" stroke="currentColor" strokeWidth="1.8" />
      <path
        d="M12 16V8.2M8.6 11.4 12 8l3.4 3.4"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function RecordControlIcon({ size = 22, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props })}>
      <circle cx="12" cy="12" r="8" stroke="currentColor" strokeWidth="2" />
      <circle cx="12" cy="12" r="4.2" fill="currentColor" />
    </svg>
  );
}

export function ChatBubbleIcon({ size = 18, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props })}>
      <path
        d="M5.5 5.5h13a1.5 1.5 0 0 1 1.5 1.5v9a1.5 1.5 0 0 1-1.5 1.5H10l-3.8 2.7v-2.7h-.7A1.5 1.5 0 0 1 4 16V7a1.5 1.5 0 0 1 1.5-1.5Z"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <circle cx="8.5" cy="11.5" r="1" fill="currentColor" />
      <circle cx="12" cy="11.5" r="1" fill="currentColor" />
      <circle cx="15.5" cy="11.5" r="1" fill="currentColor" />
    </svg>
  );
}

export function MoreDotsIcon({ size = 18, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props })}>
      <circle cx="6" cy="12" r="1.7" fill="currentColor" />
      <circle cx="12" cy="12" r="1.7" fill="currentColor" />
      <circle cx="18" cy="12" r="1.7" fill="currentColor" />
    </svg>
  );
}

export function SpeechBubbleDotsIcon({ size = 28, ...props }: IconProps) {
  return (
    <svg {...baseProps({ size, ...props })}>
      <path
        d="M5 5.5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-8.2L7 20.5v-3H5a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2Z"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <circle cx="8.6" cy="11.5" r="1.15" fill="currentColor" />
      <circle cx="12" cy="11.5" r="1.15" fill="currentColor" />
      <circle cx="15.4" cy="11.5" r="1.15" fill="currentColor" />
    </svg>
  );
}
