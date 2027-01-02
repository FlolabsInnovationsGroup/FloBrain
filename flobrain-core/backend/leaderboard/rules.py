"""Point rules, periods and visibility for the leaderboard.

These values are the working agreement until a PM or lead changes them.
They are documented in the backend README so the frontend can show the
same score guide the API uses.
"""

# Automatic awards. Hours are included because the Leaderboard API task
# asks for points when hours are logged. The overview mock currently says
# hours never feed the ranking; that product copy should be confirmed.
POINTS_TASK_COMPLETED = 25
POINTS_PER_HOUR = 10
POINTS_MASTERCLASS = 100

WEEKLY_HOURS_TARGET = 15
INTERNSHIP_MILESTONE_HOURS = (50, 100, 200, 300, 400, 500)

AVATAR_TONES = (
    "teal",
    "pink",
    "orange",
    "purple",
    "lilac",
    "green",
    "blue",
    "yellow",
)

SCORE_GUIDE = (
    {"id": "task", "label": "Complete a task", "points": POINTS_TASK_COMPLETED},
    {"id": "hour", "label": "Log one hour", "points": POINTS_PER_HOUR},
    {"id": "masterclass", "label": "Finish a masterclass", "points": POINTS_MASTERCLASS},
)

QUICK_WAYS = (
    {"id": "masterclass", "label": "Finish a masterclass", "points": POINTS_MASTERCLASS},
    {"id": "task", "label": "Complete a task", "points": POINTS_TASK_COMPLETED},
)
