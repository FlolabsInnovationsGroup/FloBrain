"use client";

import { useState } from "react";
import { ShellImage } from "./ShellImage";
import { LeadershipRightSidebar } from "./sidebars/LeadershipRightSidebar";

const TILE = { src: "/v2/shell/buddy-intern.svg", width: 25.7812, height: 27.7241 } as const;

/** Icon order matches the collapsed buddies column. */
const BUDDIES = [
  { label: "Intern Buddy", src: "/v2/shell/glyph-intern.svg", width: 12.4754, height: 9.27539 },
  { label: "Health Buddy", src: "/v2/shell/glyph-health.svg", width: 15, height: 15 },
  { label: "Space Buddy", src: "/v2/shell/glyph-space.svg", width: 15, height: 15 },
  { label: "Design Buddy", src: "/v2/shell/glyph-design.svg", width: 15, height: 15 },
  { label: "Video Editing Buddy", src: "/v2/shell/glyph-video.svg", width: 15, height: 15 },
  { label: "Legal Buddy", src: "/v2/shell/glyph-legal.svg", width: 15, height: 15 },
  { label: "Developer Buddy", src: "/v2/shell/glyph-developer.svg", width: 15, height: 15 },
  { label: "Finance Buddy", src: "/v2/shell/glyph-finance.svg", width: 15, height: 15 },
  { label: "Content Creation Buddy", src: "/v2/shell/glyph-content.svg", width: 15, height: 15 },
  { label: "Data Buddy", src: "/v2/shell/glyph-data.svg", width: 15, height: 15 },
  { label: "Research Buddy", src: "/v2/shell/glyph-research.svg", width: 15, height: 15 },
] as const;

/**
 * Collapsed AI buddies rail. Expanding it reveals the existing buddies panel.
 */
export function V2RightRail() {
  const [expanded, setExpanded] = useState(false);

  return (
    <aside
      className="fb-v2-rail"
      data-expanded={expanded ? "true" : undefined}
      aria-label="AI buddies"
    >
      <div className="fb-v2-rail-head">
        <button
          type="button"
          className="fb-v2-rail-toggle"
          aria-expanded={expanded}
          aria-label={expanded ? "Collapse AI buddies" : "Expand AI buddies"}
          onClick={() => setExpanded((value) => !value)}
        >
          <ShellImage src="/v2/shell/rail-toggle.svg" width={22.875} height={24} />
        </button>
      </div>

      {expanded ? (
        <div className="fb-v2-rail-expanded">
          <LeadershipRightSidebar buddiesOnly />
        </div>
      ) : (
        <ul className="fb-v2-rail-list">
          {BUDDIES.map((buddy) => (
            <li key={buddy.label}>
              <button
                type="button"
                className="fb-v2-rail-btn"
                title={buddy.label}
                aria-label={buddy.label}
              >
                <span className="fb-v2-buddy-tile">
                  <ShellImage src={TILE.src} width={TILE.width} height={TILE.height} />
                  <ShellImage
                    className="fb-v2-buddy-glyph fb-v2-icon"
                    src={buddy.src}
                    width={buddy.width}
                    height={buddy.height}
                  />
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </aside>
  );
}
