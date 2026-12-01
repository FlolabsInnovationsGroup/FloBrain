import { ChevronDown } from "lucide-react";
import type {
  ActivityFilterOption,
  ActivityFilterOptions,
  ActivityFilterState,
} from "../../types";

type FilterKey = keyof ActivityFilterState;

type ActivityFiltersProps = {
  filters: ActivityFilterState;
  options: ActivityFilterOptions;
  onChange: (key: FilterKey, value: string) => void;
};

type FilterSelectProps = {
  label: string;
  allLabel: string;
  value: string;
  options: ActivityFilterOption[];
  onChange: (value: string) => void;
};

function FilterSelect({ label, allLabel, value, options, onChange }: FilterSelectProps) {
  return (
    <div className="fb-v2-activity-filter">
      <select
        aria-label={label}
        value={value}
        data-active={value ? "true" : undefined}
        onChange={(event) => onChange(event.target.value)}
      >
        <option value="">{allLabel}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <ChevronDown size={14} className="fb-v2-activity-filter-icon" aria-hidden="true" />
    </div>
  );
}

/** Four independent dropdowns; the empty option resets each one. */
export function ActivityFilters({ filters, options, onChange }: ActivityFiltersProps) {
  return (
    <div className="fb-v2-activity-filters" role="group" aria-label="Filter activities">
      <FilterSelect
        label="Filter by intern"
        allLabel="All Interns"
        value={filters.userId}
        options={options.users}
        onChange={(value) => onChange("userId", value)}
      />
      <FilterSelect
        label="Filter by activity type"
        allLabel="All Activities"
        value={filters.activityType}
        options={options.activityTypes}
        onChange={(value) => onChange("activityType", value)}
      />
      <FilterSelect
        label="Filter by project"
        allLabel="All Projects"
        value={filters.projectId}
        options={options.projects}
        onChange={(value) => onChange("projectId", value)}
      />
      <FilterSelect
        label="Filter by team"
        allLabel="All Teams"
        value={filters.teamId}
        options={options.teams}
        onChange={(value) => onChange("teamId", value)}
      />
    </div>
  );
}
