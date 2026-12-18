import DataTable from "./DataTable";
import ProgressBar from "./ProgressBar";
import StatusBadge, { type StatusVariant } from "./StatusBadge";

export type Intern = {
  id: number;
  name: string;
  team: string;
  tasks: number;
  progress: number;
  status: "Active" | "Away" | "On leave";
};

type InternOverviewProps = {
  interns: Intern[];
  showViewAll?: boolean;
};

const statusVariants: Record<Intern["status"], StatusVariant> = {
  Active: "active",
  Away: "inactive",
  "On leave": "inactive",
};

export default function InternOverview({ interns, showViewAll }: InternOverviewProps) {
  return (
    <DataTable
      title="INTERN OVERVIEW"
      headings={["Intern", "Team", "Tasks", "Progress", "Status"]}
      viewAllHref={showViewAll ? "/leadership/interns" : undefined}
      viewAllLabel="View all interns"
    >
      {interns.length === 0 && (
        <tr>
          <td colSpan={5} className="text-[var(--fb-v2-text-muted)]">
            No interns to show yet.
          </td>
        </tr>
      )}
      {interns.map((intern) => (
        <tr key={intern.id}>
          <td>{intern.name}</td>
          <td>{intern.team}</td>
          <td>{intern.tasks}</td>
          <td>
            <ProgressBar value={intern.progress} label={`${intern.name} progress`} />
          </td>
          <td>
            <StatusBadge variant={statusVariants[intern.status]} label={intern.status} />
          </td>
        </tr>
      ))}
    </DataTable>
  );
}
