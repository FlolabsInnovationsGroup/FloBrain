import { ProfileBreadcrumb, StatusPill } from "./primitives";

import "./member-profile.css";

const STATUS_ROWS = [
  {
    membership: "Active member",
    membershipTone: "green" as const,
    availability: "Online",
    availabilityTone: "green" as const,
    assign: "Yes",
    messages: "Yes",
    looks: "Green dot on avatar",
  },
  {
    membership: "Active member",
    membershipTone: "green" as const,
    availability: "Away",
    availabilityTone: "orange" as const,
    assign: "Yes",
    messages: "Yes",
    looks: "Amber dot on avatar",
  },
  {
    membership: "Active member",
    membershipTone: "green" as const,
    availability: "On leave · until Jan 5",
    availabilityTone: "purple" as const,
    assign: "Yes, after a warning*",
    messages: "Yes",
    looks: "Purple dot, leave dates shown",
    assignWarn: true,
  },
  {
    membership: "Inactive · Graduated",
    membershipTone: "neutral" as const,
    availability: "Not shown",
    availabilityTone: "neutral" as const,
    assign: "No",
    messages: "No new ones",
    looks: "Grey avatar, no dot; actions locked with a reason",
    assignNo: true,
    messagesNo: true,
  },
];

export function StatusRulesScreen() {
  return (
    <main className="fb-v2-member-profile" aria-labelledby="mp-status-rules-title">
      <ProfileBreadcrumb items={[{ label: "Design spec" }, { label: "Working status rules" }]} />

      <section className="mp-card mp-status-rules" aria-labelledby="mp-status-rules-title">
        <h1 id="mp-status-rules-title" className="mp-status-rules-title">
          Two separate statuses
        </h1>

        <div className="mp-status-table-wrap">
          <table className="mp-status-table">
            <thead>
              <tr>
                <th>Membership</th>
                <th>Availability</th>
                <th>Assign new tasks</th>
                <th>One-on-one messages</th>
                <th>How it looks</th>
              </tr>
            </thead>
            <tbody>
              {STATUS_ROWS.map((row) => (
                <tr key={`${row.membership}-${row.availability}`}>
                  <td>
                    <StatusPill tone={row.membershipTone}>{row.membership}</StatusPill>
                  </td>
                  <td>
                    <StatusPill
                      tone={row.availabilityTone}
                      showDot={row.availabilityTone !== "neutral"}
                    >
                      {row.availability}
                    </StatusPill>
                  </td>
                  <td
                    className={
                      row.assignWarn ? "mp-status-warn" : row.assignNo ? "mp-status-no" : undefined
                    }
                  >
                    {row.assign}
                  </td>
                  <td className={row.messagesNo ? "mp-status-no" : undefined}>{row.messages}</td>
                  <td>{row.looks}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mp-status-rules-grid">
          <div>
            <h2 className="mp-section-heading">Who can change what</h2>
            <table className="mp-status-table">
              <thead>
                <tr>
                  <th>Status</th>
                  <th>Changed by</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Availability</td>
                  <td>The member, from their own profile (Online, Away, Leave)</td>
                </tr>
                <tr>
                  <td>Membership</td>
                  <td>The member&apos;s team lead or an admin only (Active, Inactive)</td>
                </tr>
                <tr>
                  <td>Member&apos;s own view</td>
                  <td>Membership is a read-only badge with a lock. No control.</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div>
            <h2 className="mp-section-heading">Rules</h2>
            <ul className="mp-status-rules-list">
              <li>Availability is labelled AVAILABILITY and uses round chips with a dot.</li>
              <li>Membership is labelled MEMBERSHIP and uses square badges.</li>
              <li>While inactive, availability is hidden, so the two never conflict.</li>
              <li>Inactive reasons come from the spec: Graduated, Terminated, Offboarding.</li>
              <li>
                *Assumption to confirm with the TL: members on leave can still be given tasks, after
                a warning.
              </li>
            </ul>
          </div>
        </div>
      </section>
    </main>
  );
}
