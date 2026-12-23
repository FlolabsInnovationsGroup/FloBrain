"use client";

import { useId, useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { ConfirmButton } from "@/components/v2/form/ConfirmButton";
import { useDirectorySearch } from "@/components/v2/form/useDirectorySearch";
import {
  addTeamMember,
  removeTeamMember,
  teamsKeys,
  type TeamDetailApi,
  type TeamRole,
} from "@/lib/api/teams";
import type { TeamMember } from "./types";
import { apiErrorMessage } from "@/lib/api/common";

const ROLE_OPTIONS: readonly { value: TeamRole; label: string }[] = [
  { value: "member", label: "Member" },
  { value: "intern", label: "Intern" },
  { value: "lead", label: "Lead" },
];

type TeamMembersPanelProps = {
  teamId: string;
  members: TeamMember[];
  currentUserId?: string;
  /** Team leads can add and remove people. */
  canManage: boolean;
};

export function TeamMembersPanel({ teamId, members, currentUserId, canManage }: TeamMembersPanelProps) {
  const queryClient = useQueryClient();
  const formId = useId();
  const [search, setSearch] = useState("");
  const [userId, setUserId] = useState("");
  const [role, setRole] = useState<TeamRole>("member");
  const [feedback, setFeedback] = useState("");

  const directory = useDirectorySearch(search, { enabled: canManage });
  const memberIds = new Set(members.map((member) => member.userId));
  const candidates = directory.users.filter((user) => !memberIds.has(user.id));

  const addMutation = useMutation({
    mutationFn: () => addTeamMember(teamId, { user_id: userId, role }),
    onSuccess: (team: TeamDetailApi) => {
      queryClient.setQueryData(teamsKeys.detail(teamId), team);
      // The detail is already fresh; refresh only the list.
      void queryClient.invalidateQueries({ queryKey: teamsKeys.all, exact: true });
      setUserId("");
      setSearch("");
      setFeedback("");
    },
    onError: (error) => setFeedback(apiErrorMessage(error, "Couldn't add the member.")),
  });

  const removeMutation = useMutation({
    mutationFn: (memberId: string) => removeTeamMember(teamId, memberId),
    onSuccess: () => {
      setFeedback("");
      void queryClient.invalidateQueries({ queryKey: teamsKeys.all });
    },
    onError: (error) => setFeedback(apiErrorMessage(error, "Couldn't remove the member.")),
  });

  function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!userId) {
      setFeedback("Choose a person to add.");
      return;
    }
    addMutation.mutate();
  }

  return (
    <section className="fb-teams-members" aria-labelledby={`${formId}-heading`}>
      <h3 id={`${formId}-heading`}>MEMBERS ({members.length})</h3>

      {members.length === 0 ? (
        <p className="fb-teams-status text-sm">No members yet.</p>
      ) : (
        <ul className="fb-teams-members-list">
          {members.map((member) => (
            <li key={member.userId} className="fb-teams-member">
              <span>
                {member.name}
                <span className="fb-teams-member-role">{member.role}</span>
              </span>
              {canManage && member.userId !== currentUserId ? (
                <ConfirmButton
                  label={`Remove ${member.name}`}
                  question={`Remove ${member.name} from the team?`}
                  confirmLabel="Yes, remove"
                  disabled={removeMutation.isPending}
                  onConfirm={() => removeMutation.mutate(member.userId)}
                >
                  Remove
                </ConfirmButton>
              ) : null}
            </li>
          ))}
        </ul>
      )}

      {canManage ? (
        <form className="fb-teams-add-member" onSubmit={handleAdd} aria-label="Add a team member">
          <label>
            Search people
            <input
              type="search"
              value={search}
              maxLength={100}
              placeholder="Name or email"
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
          <label>
            Person
            <select value={userId} onChange={(event) => setUserId(event.target.value)}>
              <option value="">
                {directory.isLoading ? "Searching…" : candidates.length ? "Choose a person" : "No matches"}
              </option>
              {candidates.map((user) => (
                <option key={user.id} value={user.id}>
                  {user.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Role
            <select value={role} onChange={(event) => setRole(event.target.value as TeamRole)}>
              {ROLE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          <button type="submit" className="fb-teams-btn" disabled={addMutation.isPending}>
            {addMutation.isPending ? "Adding…" : "Add member"}
          </button>
        </form>
      ) : null}

      {directory.isError && canManage ? (
        <p className="fb-teams-feedback" role="alert">
          {apiErrorMessage(directory.error, "Couldn't search people.")}
        </p>
      ) : null}
      {feedback ? (
        <p className="fb-teams-feedback" role="alert">
          {feedback}
        </p>
      ) : null}
    </section>
  );
}
