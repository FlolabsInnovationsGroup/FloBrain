"use client";

import {
  ChevronLeft,
  ChevronRight,
  CodeXml,
  Coins,
  Database,
  FilePenLine,
  GraduationCap,
  HeartPulse,
  Orbit,
  Scale,
  Scan,
  SquarePlay,
  ZoomIn,
} from "lucide-react";
import { useState } from "react";

// Quick-access tools. Placeholders until each tool has its own panel.
const RAIL_ITEMS = [
  { label: "Masterclass", Icon: GraduationCap },
  { label: "Wellbeing", Icon: HeartPulse },
  { label: "Explore", Icon: Orbit },
  { label: "Focus mode", Icon: Scan },
  { label: "Media", Icon: SquarePlay },
  { label: "Decisions", Icon: Scale },
  { label: "Code", Icon: CodeXml },
  { label: "Budget", Icon: Coins },
  { label: "Notes", Icon: FilePenLine },
  { label: "Storage", Icon: Database },
  { label: "Zoom", Icon: ZoomIn },
] as const;

/** Narrow quick-tools column; the toggle widens it to show labels. */
export function V2RightRail() {
  const [expanded, setExpanded] = useState(false);
  const ToggleIcon = expanded ? ChevronRight : ChevronLeft;

  return (
    <aside
      className="fb-v2-rail"
      data-expanded={expanded ? "true" : undefined}
      aria-label="Quick tools"
    >
      <div className="fb-v2-rail-head">
        <button
          type="button"
          className="fb-v2-rail-toggle"
          aria-expanded={expanded}
          aria-label={expanded ? "Collapse quick tools" : "Expand quick tools"}
          onClick={() => setExpanded((value) => !value)}
        >
          <ToggleIcon size={16} strokeWidth={2.5} aria-hidden="true" />
        </button>
      </div>

      <ul className="fb-v2-rail-list">
        {RAIL_ITEMS.map(({ label, Icon }) => (
          <li key={label}>
            <button type="button" className="fb-v2-rail-btn" title={label} aria-label={label}>
              <span className="fb-v2-rail-icon">
                <Icon size={15} aria-hidden="true" />
                <span className="fb-v2-rail-dot" aria-hidden="true" />
              </span>
              <span className="fb-v2-rail-label">{label}</span>
            </button>
          </li>
        ))}
      </ul>
    </aside>
  );
}
