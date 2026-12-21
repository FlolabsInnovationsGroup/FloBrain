# time_tracking

Time tracking for FloBrain: a `TimeEntry` model, a start/stop timer, and weekly time reports for a user and for a team. Built for the Time Tracker UI.

## Endpoints

All endpoints need the usual `Authorization: Bearer <access token>` header.

| Endpoint | What it does |
|---|---|
| `POST /api/time/start/` | Start a timer on a task. Body: `task_id`, optional `project_id`. |
| `POST /api/time/stop/` | Stop the running timer and save `duration_seconds`. |
| `GET /api/time/entries/` | The signed-in user's entries, newest first. Optional `task_id`, `from`, `to` (dates, `YYYY-MM-DD`), `limit` (default 100, max 500), `offset`. |
| `GET /api/time/report/me/` | Total hours for the week, by task, by board, and per day. |
| `GET /api/time/report/team/{id}/` | Hours per member, per project, and this week against last week. Team leads only. |

Both reports take an optional `?week_of=YYYY-MM-DD` (any date inside the week you want). The default is the current week.

## Rules

- **One running timer per user.** Starting while one is running returns `409` with the running entry. The database enforces this, so two simultaneous requests cannot both succeed.
- **Who can time a task:** anyone who can see it (same rule as task comments).
- **Project is optional.** If given, it must belong to the same team as the task's board, otherwise `400`. Tasks on personal boards have no team, so they cannot take a project.
- **Team report access:** only a user with role `lead` in that team. Everyone else gets `403`. An unknown team is `404`.
- **What counts in a report:** only stopped entries. An entry belongs to the week and day in which it **started**, in `REPORT_TIMEZONE`. A timer that runs past midnight is not split. A running timer is not counted until it is stopped.
- **Hours** are `seconds / 3600` rounded to 2 decimals. Every row also carries the exact `seconds`.

## How an entry joins to everything

```
TimeEntry.user              -> users.User
TimeEntry.task              -> tasks.Task
TimeEntry.task.board        -> tasks.Board
TimeEntry.task.board.team   -> teams.Team       (NULL on personal boards)
TimeEntry.project           -> projects.Project (optional, chosen when the timer starts)
```

`Task` and `Board` have no link to `Project`, so the project is stored on the entry. Hours without a project appear as "Unassigned" in the team report.

All of these are many-to-one joins, and every report aggregation reads `time_entries` only, so sums cannot be inflated by joins. Tests check that members, projects and totals all add up to the same number.

## Settings

| Setting (env var) | Default | Meaning |
|---|---|---|
| `WEEK_START_DAY` | `monday` | First day of the report week. A weekday name or `0` to `6` (Monday = 0). |
| `REPORT_TIMEZONE` | `UTC` | IANA time zone in which weeks and days are cut, for example `Africa/Lagos`. |

## Examples

### POST /api/time/start/ (201)
```json
{
  "id": 13,
  "task_id": 1,
  "task_title": "Build API",
  "board_id": 1,
  "board_name": "Alpha Board",
  "project_id": 1,
  "project_name": "Project X",
  "started_at": "2026-11-30T09:00:00Z",
  "stopped_at": null,
  "duration_seconds": null,
  "is_running": true
}
```

### POST /api/time/start/ while a timer is running (409)
```json
{
  "detail": "A timer is already running. Stop it before starting another.",
  "running_entry": {
    "id": 13,
    "task_id": 1,
    "task_title": "Build API",
    "board_id": 1,
    "board_name": "Alpha Board",
    "project_id": 1,
    "project_name": "Project X",
    "started_at": "2026-11-30T09:00:00Z",
    "stopped_at": null,
    "duration_seconds": null,
    "is_running": true
  }
}
```

### POST /api/time/stop/ (200)
```json
{
  "id": 13,
  "task_id": 1,
  "task_title": "Build API",
  "board_id": 1,
  "board_name": "Alpha Board",
  "project_id": 1,
  "project_name": "Project X",
  "started_at": "2026-11-30T09:00:00Z",
  "stopped_at": "2026-11-30T10:30:15Z",
  "duration_seconds": 5415,
  "is_running": false
}
```

### GET /api/time/entries/ (200)
```json
[
  {
    "id": 13,
    "task_id": 1,
    "task_title": "Build API",
    "board_id": 1,
    "board_name": "Alpha Board",
    "project_id": 1,
    "project_name": "Project X",
    "started_at": "2026-11-30T09:00:00Z",
    "stopped_at": "2026-11-30T10:30:15Z",
    "duration_seconds": 5415,
    "is_running": false
  }
]
```

### GET /api/time/report/me/?week_of=2026-11-25 (200)
```json
{
  "week": {
    "start_date": "2026-11-23",
    "end_date": "2026-11-29",
    "timezone": "UTC",
    "week_start_day": "monday"
  },
  "total_seconds": 23400,
  "total_hours": 6.5,
  "by_task": [
    {
      "task_id": 1,
      "title": "Build API",
      "board_id": 1,
      "board_name": "Alpha Board",
      "seconds": 11700,
      "hours": 3.25
    },
    {
      "task_id": 2,
      "title": "Review PR",
      "board_id": 1,
      "board_name": "Alpha Board",
      "seconds": 6300,
      "hours": 1.75
    },
    {
      "task_id": 3,
      "title": "Write spec",
      "board_id": 3,
      "board_name": "Personal Board",
      "seconds": 5400,
      "hours": 1.5
    }
  ],
  "by_board": [
    {
      "board_id": 1,
      "board_name": "Alpha Board",
      "seconds": 18000,
      "hours": 5.0
    },
    {
      "board_id": 3,
      "board_name": "Personal Board",
      "seconds": 5400,
      "hours": 1.5
    }
  ],
  "daily": [
    {
      "date": "2026-11-23",
      "seconds": 9000,
      "hours": 2.5
    },
    {
      "date": "2026-11-24",
      "seconds": 8100,
      "hours": 2.25
    },
    {
      "date": "2026-11-25",
      "seconds": 2700,
      "hours": 0.75
    },
    {
      "date": "2026-11-26",
      "seconds": 0,
      "hours": 0.0
    },
    {
      "date": "2026-11-27",
      "seconds": 0,
      "hours": 0.0
    },
    {
      "date": "2026-11-28",
      "seconds": 0,
      "hours": 0.0
    },
    {
      "date": "2026-11-29",
      "seconds": 3600,
      "hours": 1.0
    }
  ]
}
```

### GET /api/time/report/team/1/?week_of=2026-11-25 (200, team lead)
```json
{
  "team": {
    "id": 1,
    "name": "Alpha"
  },
  "week": {
    "start_date": "2026-11-23",
    "end_date": "2026-11-29",
    "timezone": "UTC",
    "week_start_day": "monday"
  },
  "previous_week": {
    "start_date": "2026-11-16",
    "end_date": "2026-11-22",
    "timezone": "UTC",
    "week_start_day": "monday"
  },
  "total_seconds": 25200,
  "total_hours": 7.0,
  "by_member": [
    {
      "user_id": "2476747e-ff23-4bbf-bb51-e21dea8ee499",
      "name": "ana",
      "seconds": 16200,
      "hours": 4.5,
      "previous_seconds": 7200,
      "previous_hours": 2.0,
      "change_seconds": 9000,
      "change_hours": 2.5
    },
    {
      "user_id": "26fc7359-9dc8-40dd-a9d1-759e558cc258",
      "name": "ben",
      "seconds": 7200,
      "hours": 2.0,
      "previous_seconds": 10800,
      "previous_hours": 3.0,
      "change_seconds": -3600,
      "change_hours": -1.0
    },
    {
      "user_id": "1aa60f14-d96c-4bd7-92df-f277eed3e582",
      "name": "lead",
      "seconds": 1800,
      "hours": 0.5,
      "previous_seconds": 3600,
      "previous_hours": 1.0,
      "change_seconds": -1800,
      "change_hours": -0.5
    },
    {
      "user_id": "969c5ca2-90c8-4c7c-9dcf-9311febf543f",
      "name": "ivy",
      "seconds": 0,
      "hours": 0.0,
      "previous_seconds": 0,
      "previous_hours": 0.0,
      "change_seconds": 0,
      "change_hours": 0.0
    }
  ],
  "by_project": [
    {
      "project_id": 1,
      "name": "Project X",
      "seconds": 18000,
      "hours": 5.0,
      "previous_seconds": 10800,
      "previous_hours": 3.0,
      "change_seconds": 7200,
      "change_hours": 2.0
    },
    {
      "project_id": 2,
      "name": "Project Y",
      "seconds": 5400,
      "hours": 1.5,
      "previous_seconds": 10800,
      "previous_hours": 3.0,
      "change_seconds": -5400,
      "change_hours": -1.5
    },
    {
      "project_id": null,
      "name": "Unassigned",
      "seconds": 1800,
      "hours": 0.5,
      "previous_seconds": 0,
      "previous_hours": 0.0,
      "change_seconds": 1800,
      "change_hours": 0.5
    }
  ],
  "week_over_week": {
    "current_seconds": 25200,
    "current_hours": 7.0,
    "previous_seconds": 21600,
    "previous_hours": 6.0,
    "change_seconds": 3600,
    "change_hours": 1.0,
    "change_percent": 16.67
  }
}
```

### GET /api/time/report/team/1/ as a regular member (403)
```json
{
  "detail": "Only a lead of this team can view its time report."
}
```

## Running the tests

From `flobrain-core/backend`, with the same environment variables as `.github/workflows/core-backend-ci.yml` (SQLite):

```
python manage.py test time_tracking
python manage.py makemigrations --check --dry-run
```

The report tests use small fixtures with hand-computed hours (the arithmetic is written in each test file), plus tests for week boundaries, other time zones, a Sunday week start, and a daylight-saving week.

## Known limits and decisions to revisit

- `TimeEntry.task` uses `CASCADE`, like the other foreign keys in this repo. **Deleting a task deletes its logged hours.** If history must survive, this needs a different design.
- Per-project hours are only as complete as the tagging: the UI needs a project picker for the numbers to fill in.
- One report time zone applies to the whole team, even when members are in different time zones.

## Flo-Timer V2 and Kimai

The team chose Kimai as the open-source time-tracking engine (Notion: "Research open source time tracking tools"). Following the research recommendation, FloBrain keeps the UI, the rules and the source of truth; Kimai runs as a separate service behind an adapter:

```
FloBrain UI -> FloBrain API (time_tracking) -> time_tracking/kimai (adapter) -> Kimai REST API -> Kimai
```

### New endpoints

| Endpoint | What it does |
|---|---|
| `POST /api/time/start/` | Now also takes `task_label` (typed task), `description`, `room_id` (a Flo-Chat room you belong to). `task_id` is optional when `task_label` or `description` is given. |
| `GET /api/time/current/` | `{entry, server_time}`: the active session (running or paused) or `null`. |
| `PATCH /api/time/current/` | Edit `description`, `task_id`, `task_label`, `room_id`, `project_id` while tracking. |
| `POST /api/time/pause/` / `POST /api/time/resume/` | Pause and resume. Paused time is not counted. A paused session still blocks a new one (409). |
| `POST /api/time/stop/` | Also works while paused. |
| `POST /api/time/entries/` | "Log time": `date` + `start` + `end` (`HH:MM`, report time zone) or `start_time` + `end_time`, plus `task_id`/`task_label`, `project_id`, `room_id`, `description`. 409 `{"code": "overlap"}` if it overlaps logged time; no future time; max 24h. |
| `GET/PATCH/DELETE /api/time/entries/{id}/` | Read, edit (links, description, times) or delete your own entry. Editing the times of a paused-and-resumed entry makes it one continuous block. |
| `GET/POST /api/time/goals/`, `PATCH/DELETE /api/time/goals/{id}/` | Personal goals: `title`, `scope` (`general`/`project`/`task`), optional `project_id` or `task_id`, `target_hours`, `start_date`, `end_date`, `note`. Responses add `tracked_hours`, `percent` and `status` (`on_track`/`at_risk`/`completed`). Legacy `period` (`deadline`/`weekly`/`monthly`) and `deadline` goals still work. |
| `GET /api/time/kimai/status/` | Admins: Kimai on/off, reachable, version, pending/retrying/failed counts. |

### Goals

Goals are personal: users only list and edit their own goals.

- `scope` is `general`, `project` or `task`. The linked `project_id`/`task_id`
  must match it; a project or task the user cannot access is a `404`.
- `tracked_hours` counts only completed entries whose start day, in
  `REPORT_TIMEZONE`, is inside the inclusive `start_date` to `end_date` range.
  General goals count all of the user's entries, project goals count entries
  linked to that project, and task goals count entries linked to that task.
- `status` is `completed` when tracked hours reach `target_hours`, `at_risk`
  when progress is behind the share of the date range that has passed, and
  `on_track` otherwise (including before the goal starts).
- `end_date` cannot be earlier than `start_date`; `target_hours` must be more
  than 0 and at most 1000.
- `GET /api/time/goals/` returns a flat list. All goals are summed in one
  aggregate query, so the query count does not grow with the number of goals.

Legacy deadline/weekly/monthly goals keep their original fields and rolling
windows. Their `start_date`/`end_date` stay `null`, and `date_label`/`note`
remain available for the older screen.

```json
POST /api/time/goals/
{
  "title": "Ship goals API",
  "scope": "project",
  "project_id": 1,
  "target_hours": 10,
  "start_date": "2026-12-01",
  "end_date": "2026-12-31",
  "note": "Focus time"
}
```

```json
201 Created
{
  "id": "0f6b9f0e-5f9e-4a3a-9b5e-0f6b9f0e5f9e",
  "title": "Ship goals API",
  "scope": "project",
  "project_id": 1,
  "project_name": "Project X",
  "task_id": null,
  "task_title": null,
  "target_hours": 10.0,
  "target_seconds": 36000,
  "start_date": "2026-12-01",
  "end_date": "2026-12-31",
  "note": "Focus time",
  "period": "deadline",
  "deadline": "2026-12-31",
  "created_at": "2026-12-14T09:00:00Z",
  "tracked_seconds": 12600,
  "tracked_hours": 3.5,
  "percent": 35.0,
  "progress": 35,
  "status": "at_risk",
  "date_label": "Deadline · Dec 31"
}
```

Every entry now also returns `title`, `task_label`, `description`, `room_id`, `room_name`, `source` (`timer`/`manual`), `state` (`running`/`paused`/`stopped`), `elapsed_seconds`, `paused_at`, `paused_seconds`, `is_paused` and `kimai_sync` (`disabled`/`pending`/`synced`/`failed`).

### How the Kimai sync works

- Each uninterrupted stretch of work is a `TimeSegment` and becomes one Kimai timesheet, so pause/resume (not native in Kimai) gives correct totals in Kimai too.
- Every change marks the entry `kimai_pending` and queues `time_tracking.tasks.sync_time_entry` after the transaction commits. If Kimai is down, the timer keeps working; the sync retries with back-off (1, 2, 4 ... 128 minutes), and `kimai-sync-sweep` in Celery beat picks up anything left over. 4xx errors are not retried automatically (see `kimai/status/`).
- The sync is state-based and idempotent. Each Kimai description ends with `[FloBrain #<segment id>]`, which lets a retry find a timesheet created by an interrupted run instead of making a duplicate.
- Mapping: FloBrain member -> Kimai user (`flobrain_<id>`, time zone UTC, random password never stored), team -> customer, project -> project (or "<team> - General"), one global activity "FloBrain work" (or `KIMAI_ACTIVITY_ID`). Tags: `flobrain`, `task-<id>`, `room-<id>`, `manual`.
- Deleting an entry deletes its Kimai timesheets (`KimaiTombstone` queue).

### Setting it up

1. Start Kimai: `docker compose --profile kimai up -d` (MySQL + `kimai/kimai2`). Set `KIMAI_DB_PASSWORD`, `KIMAI_DB_ROOT_PASSWORD`, `KIMAI_APP_SECRET`, `KIMAI_ADMINPASS` in `.env` first.
2. Open http://127.0.0.1:8001, log in as `admin`, and create an API token (profile > API access). The admin is a super admin, which is needed to create users and timesheets for members.
3. Put the token in `.env` as `KIMAI_API_TOKEN` and restart `web`, `celery` and `celery-beat`.
4. Check: `python manage.py kimai_sync --check`. Copy existing entries: `python manage.py kimai_sync --backfill`.

| Setting | Default | Meaning |
|---|---|---|
| `KIMAI_URL` | empty (off) | Kimai base URL. Must be https unless `KIMAI_ALLOW_HTTP=true` (Docker network only). |
| `KIMAI_API_TOKEN` | empty (off) | Token of the Kimai service account. Never commit it. |
| `KIMAI_ACTIVITY_ID` | empty | Use an existing Kimai activity instead of creating "FloBrain work". |
| `KIMAI_SYNC_INTERVAL_SECONDS` | `120` | How often the retry sweep runs. |
| `KIMAI_TIMEOUT_SECONDS`, `KIMAI_VERIFY_TLS` | `10`, `true` | HTTP options. |
| `KIMAI_CUSTOMER_COUNTRY`, `KIMAI_CUSTOMER_CURRENCY` | `US`, `USD` | Used when the adapter creates Kimai customers. |

Licence note from the research: Kimai is AGPL-3.0. Running it unmodified as a separate service behind this API boundary is the recommended setup; get the legal review the research asks for before production.
