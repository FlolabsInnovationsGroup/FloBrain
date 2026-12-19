"use client";

import Link from "next/link";

import { DesignScrollbar } from "@/components/v2/tasks/DesignScrollbar";

import { TeamMembersPanel } from "./TeamMembersPanel";
import { TeamProjectProgress } from "./TeamProjectProgress";
import type { TeamDetail } from "./types";

type TeamDetailsProps = {
  team: TeamDetail;
  currentUserId?: string;
  /** True for team leads: shows add/remove member controls. */
  canManage?: boolean;
};

/**
 * Team details content from Lead Controls Figma (frame 19:680).
 * Shared V2 chrome (nav + create CTAs) stays in PageStructure — this is
 * only the center content: back link, header, project progress, project rows.
 */
export function TeamDetails({ team, currentUserId, canManage = false }: TeamDetailsProps) {
  const [featured, ...restProjects] = team.projects;
  const title = /team/i.test(team.name) ? team.name.toUpperCase() : `${team.name} TEAM`.toUpperCase();

  return (
    <div className="fb-teams-detail">
      <Link href="/leadership/teams" className="fb-teams-detail-back">
        <span className="fb-teams-detail-back-arrow" aria-hidden="true" />
        Back to Teams
      </Link>

      <DesignScrollbar
        className="fb-teams-detail-row"
        viewportClassName="fb-teams-detail-viewport"
      >
        <div className="fb-teams-detail-body">
          <header className="fb-teams-detail-header">
            <div className="fb-teams-detail-identity">
              <div className="fb-teams-detail-avatar" aria-hidden />
              <div className="fb-teams-detail-copy">
                <h2 className="fb-teams-detail-title">{title}</h2>
                <p className="fb-teams-detail-lead">Lead: {team.lead}</p>
                {team.department ? (
                  <p className="fb-teams-detail-lead">Department: {team.department}</p>
                ) : null}
                <p className="fb-teams-detail-description">{team.description}</p>
              </div>
            </div>

            <dl className="fb-teams-detail-stats">
              <div>
                <dt>{team.blockers}</dt>
                <dd>Blockers</dd>
              </div>
              <div>
                <dt>{team.activeProjects}</dt>
                <dd>Active Projects</dd>
              </div>
              <div>
                <dt>{team.activeInterns}</dt>
                <dd>Active Interns</dd>
              </div>
            </dl>
          </header>

          {featured ? (
            <TeamProjectProgress project={featured} />
          ) : (
            <p className="fb-teams-status text-sm">This team has no projects yet.</p>
          )}

          <ul className="fb-teams-detail-project-list">
            {restProjects.map((project) => (
              <li key={project.id}>
                <article className="fb-teams-detail-project-row">
                  <h3>
                    <Link href={`/leadership/projects/${project.id}`}>PROJECT: {project.name}</Link>
                  </h3>
                </article>
              </li>
            ))}
          </ul>

          <TeamMembersPanel
            teamId={team.id}
            members={team.members}
            currentUserId={currentUserId}
            canManage={canManage}
          />
        </div>
      </DesignScrollbar>
    </div>
  );
}
