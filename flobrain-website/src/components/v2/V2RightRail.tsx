"use client";

import {
  Bot,
  Cloud,
  Copy,
  Database,
  FileText,
  Glasses,
  HeartHandshake,
  IdCard,
  Image as ImageIcon,
  Link2,
  PanelRightClose,
  PanelRightOpen,
  ZoomIn,
} from "lucide-react";
import { useState } from "react";

// Quick-access tools. Placeholders until each tool has its own panel.
const RAIL_ITEMS = [
  { label: "Focus mode", Icon: Glasses },
  { label: "Wellbeing", Icon: HeartHandshake },
  { label: "Links", Icon: Link2 },
  { label: "Media", Icon: ImageIcon },
  { label: "Profile card", Icon: IdCard },
  { label: "Cloud files", Icon: Cloud },
  { label: "AI buddy", Icon: Bot },
  { label: "Clipboard", Icon: Copy },
  { label: "Notes", Icon: FileText },
  { label: "Storage", Icon: Database },
  { label: "Zoom", Icon: ZoomIn },
] as const;

/** Narrow quick-tools column; the toggle widens it to show labels. */
export function V2RightRail() {
  const [expanded, setExpanded] = useState(false);
  const ToggleIcon = expanded ? PanelRightClose : PanelRightOpen;

  return (
    <aside
      className="fb-v2-rail"
      data-expanded={expanded ? "true" : undefined}
      aria-label="Quick tools"
    >
      <button
        type="button"
        className="fb-v2-rail-toggle"
        aria-expanded={expanded}
        aria-label={expanded ? "Collapse quick tools" : "Expand quick tools"}
        onClick={() => setExpanded((value) => !value)}
      >
        <ToggleIcon size={14} aria-hidden="true" />
      </button>

      <ul className="fb-v2-rail-list">
        {RAIL_ITEMS.map(({ label, Icon }) => (
          <li key={label}>
            <button type="button" className="fb-v2-rail-btn" title={label} aria-label={label}>
              <Icon size={14} aria-hidden="true" />
              <span className="fb-v2-rail-label">{label}</span>
            </button>
          </li>
        ))}
      </ul>
    </aside>
  );
}
