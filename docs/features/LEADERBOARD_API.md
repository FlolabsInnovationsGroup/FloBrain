# Leaderboard API

Backend for `/leaderboard`, `/leaderboard/rankings`, `/leaderboard/badges` and `/leaderboard/challenges`.

All endpoints need `Authorization: Bearer <access token>`. Errors use `{"detail": "..."}`.

## Decisions used until a PM or lead changes them

These were not signed off on the Notion task. They follow existing FloBrain behaviour and the Leaderboard screens so the API can ship.

### How points are earned

| Event | Points | Source | Paid once per |
|---|---|---|---|
| Task marked done | 25 | `task` | task id |
| Each full hour on a completed time entry | 10 | `time` | time entry id |
| Masterclass finished | 100 | `masterclass` | assignment id |
| Badge unlocked | badge bonus | `badge` | badge id |
| Challenge completed | challenge bonus | `challenge` | challenge id |
| Lead or admin adjustment | any non-zero integer | `manual` | not unique; reason required |

Partial hours are rounded down: 90 minutes awards 10 points, not 15.

The Overview mock currently says hours never feed the ranking. This API **does** award 10 points per logged hour because the Leaderboard API task asks for points when hours are logged. Confirm with the PM if the mock copy should win.

Scorecard ratings appear on the Overview only as existing lead-review data is not part of this first API. They do not award points yet.

Totals always come from `leaderboard_point_ledger`. Re-saving the same completed task, time entry or masterclass does not add a second row.

### This week and this term

- **This week** uses the same window as time reports: `WEEK_START_DAY` (default Monday) at midnight in `REPORT_TIMEZONE` (default UTC), through the following week start.
- **This term** is the calendar year, matching Flo-Cash: 1 January 00:00 through 1 January next year in the Django timezone.

### Who sees what

- Any signed-in user can read Overview, Rankings, Badges and Challenges.
- Rankings list people with team role `intern` or `member`, plus the caller.
- Interns see the full ranking, not only their own place.
- `POST /api/leaderboard/points/` is limited to admins, holders of the global `team_lead` role, and leads of a team. A team lead can adjust points only for members of a team they lead.

## Endpoints

### `GET /api/leaderboard/overview/`

```json
{
  "intern": {
    "name": "intern",
    "statusLabel": "On track",
    "team": "UX Design",
    "lead": "lead",
    "asOfDate": "01/02/2027"
  },
  "statCards": [
    {"id": "points-rank", "label": "Points Rank", "value": "#1", "note": "of 2 interns"},
    {"id": "engagement-points", "label": "Engagement Points", "value": "75", "note": "+75 this week", "noteTone": "success"},
    {"id": "badges", "label": "Badges", "value": "1/1", "note": "0 to unlock"},
    {"id": "internship-hours", "label": "Internship Hours", "value": "0%", "note": "0 of 500 hours", "ringPercent": 0}
  ],
  "tracked": {
    "meta": "counted by the portal · confirmed by your lead",
    "rows": [
      {"id": "hours", "label": "Hours logged", "source": "Flo-Timer", "percent": 0, "value": "0 / 15h", "status": "open"}
    ],
    "legend": "Green = lead confirmed. Amber = lead flagged a mistake (note sent). Open = waiting on lead."
  },
  "internshipProgress": {
    "meta": "hours track completion",
    "hoursLogged": 0,
    "hoursTotal": 500,
    "milestonesSummary": "0 of 6 milestones",
    "milestones": [{"id": "50", "hours": "50h", "date": "", "state": "current"}],
    "note": "Hours count toward internship completion and award points when logged."
  },
  "engagement": {
    "meta": "points only · this term",
    "podium": [{"rank": 1, "name": "intern", "initials": "IN", "points": 75, "tone": "teal"}],
    "rankings": [],
    "showAllLabel": "Show all 2 interns"
  },
  "teamRankings": {
    "meta": "sum of each team's engagement points",
    "rows": [],
    "currentTeamLabel": "Your team",
    "footnote": "Team points add up every member's engagement points."
  },
  "challenges": {"meta": "bonus on top of task points", "items": []},
  "learning": {"meta": "time = hours · output = points", "stats": [], "modules": []},
  "badges": {"meta": "1 of 1 earned · milestone badges, earned once", "earnedCount": 1, "totalCount": 1, "pointsFromBadges": 50, "items": []},
  "scoreGuide": {
    "meta": "same scale for every intern",
    "rules": [
      {"id": "task", "label": "Complete a task", "points": 25},
      {"id": "hour", "label": "Log one hour", "points": 10},
      {"id": "masterclass", "label": "Finish a masterclass", "points": 100}
    ]
  }
}
```

### `GET /api/leaderboard/rankings/?period=week|term&team_id=`

`period` defaults to `term`. Large lists use `page` and `page_size` (default 10).

```json
{
  "title": "All Interns",
  "meta": "engagement points only",
  "periods": [{"id": "week", "label": "This week"}, {"id": "term", "label": "Whole term"}],
  "activePeriodId": "term",
  "searchPlaceholder": "Search interns",
  "rows": [
    {
      "rank": 1,
      "id": "…",
      "name": "intern",
      "initials": "IN",
      "tone": "teal",
      "team": "UX Design",
      "badgesEarned": 1,
      "badgesTotal": 1,
      "weekPoints": 75,
      "points": 75,
      "rankDelta": 0,
      "isCurrentUser": true
    }
  ],
  "pageSize": 10,
  "pagination": {"count": 2, "page": 1, "page_size": 10, "total_pages": 1, "has_next": false, "has_previous": false},
  "position": {
    "title": "Your Position",
    "rank": 1,
    "totalInterns": 2,
    "rankDelta": 0,
    "rankDeltaLabel": "No change since last week",
    "nextTarget": {"name": "", "rank": 1, "pointsToPass": 0, "progressPercent": 100},
    "quickWaysLabel": "Quickest ways to earn them",
    "quickWays": [{"id": "masterclass", "label": "Finish a masterclass", "points": 100}]
  },
  "pointsByWeek": {"title": "Points by Week", "meta": "last 8 weeks", "weeks": []},
  "teams": []
}
```

### `GET /api/leaderboard/badges/`

```json
{
  "meta": "1 of 10 earned · milestone badges, earned once",
  "viewMeta": "milestone badges · earned once · points added when unlocked",
  "earnedCount": 1,
  "totalCount": 10,
  "pointsFromBadges": 50,
  "items": [
    {
      "id": "first-task",
      "name": "First Task",
      "bonus": 50,
      "earned": true,
      "ringTone": "bronze",
      "tier": "bronze",
      "description": "Complete 1 task",
      "earnedDate": "Earned Jan. 2"
    },
    {
      "id": "century-club",
      "name": "Century Club",
      "bonus": 200,
      "earned": false,
      "ringTone": "muted",
      "tier": "gold",
      "description": "100 tasks completed",
      "progress": {"current": 1, "total": 100},
      "remainingLabel": "99 tasks to go"
    }
  ],
  "pagination": {"count": 10, "page": 1, "page_size": 25, "total_pages": 1, "has_next": false, "has_previous": false}
}
```

### `GET /api/leaderboard/challenges/`

```json
{
  "asOf": "2027-01-02",
  "challenges": [
    {
      "id": "task-sprint",
      "title": "Task Sprint",
      "description": "Complete 2 tasks",
      "bonusPoints": 80,
      "status": "active",
      "current": 1,
      "target": 2,
      "endsOn": "2027-01-08"
    }
  ],
  "pagination": {"count": 1, "page": 1, "page_size": 25, "total_pages": 1, "has_next": false, "has_previous": false}
}
```

`status` is `active`, `completed`, `upcoming` or `missed`. Completed items include `completedOn`. Upcoming items include `startsOn`.

### `POST /api/leaderboard/points/`

Team leads and admins only.

```json
{"user_id": "…", "points": 15, "reason": "Helped a teammate"}
```

Use a negative `points` value to remove points. `reason` is required.

```json
{
  "id": "…",
  "user_id": "…",
  "points": 15,
  "reason": "Helped a teammate",
  "source": "manual",
  "created_at": "2027-01-02T12:00:00+00:00"
}
```

An intern receives `403` and `{"detail": "Only team leads and admins can give or remove points."}`.
