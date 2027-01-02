#  Backend Structure
```
backend/
├── venv/                 <-- Your isolated Python environment
├── .gitignore            <-- VERY IMPORTANT (keeps venv out of Git)
├── requirements.txt      <-- Dependencies list
├── manage.py             <-- The command center
├── flobrain/             <-- The "Project Configuration" (Settings, URLs)
│   ├── __init__.py
│   ├── asgi.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
└── users/                <-- Your Django App (Business logic)
    ├── __init__.py
    ├── admin.py
    ├── apps.py
    ├── migrations/
    ├── models.py
    ├── tests.py
    └── views.py
```

# FloBrain Backend API

This is the Django + PostgreSQL backend for the FloBrain application. It is fully containerized using Docker to ensure a consistent development environment.

## Leaderboard API

Signed-in users can read `/api/leaderboard/overview/`, `/api/leaderboard/rankings/`, `/api/leaderboard/badges/` and `/api/leaderboard/challenges/`. Team leads and admins can `POST /api/leaderboard/points/` with a required `reason`. Response examples for the frontend are in [`docs/features/LEADERBOARD_API.md`](../../docs/features/LEADERBOARD_API.md).

### Point rules

Totals always come from the points ledger. The same task, time entry, masterclass, badge or challenge cannot pay a user twice.

| Event | Points |
|---|---|
| Task marked done | 25 |
| Each full hour on a completed time entry | 10 |
| Masterclass finished | 100 |
| Badge unlocked | the badge's bonus points |
| Challenge completed | the challenge's bonus points |
| Lead or admin adjustment | any non-zero integer, reason required |

Partial hours round down. **This week** is the report week (`WEEK_START_DAY` / `REPORT_TIMEZONE`). **This term** is the calendar year, matching Flo-Cash. Interns see the full ranking. The Overview mock currently says hours never feed the ranking; this API awards hour points because the Leaderboard task asked for them. Confirm with the PM if that copy should win.

Badges and challenges are edited in the Django admin.

## Model Registry API

The authenticated Model Registry CRUD API is available at `/api/model-registry/`. It stores the provider, provider type, supported inputs, and capabilities for each AI model available to FloBrain. This change provides the backend API and Django admin integration; the website interface is deferred. See [`docs/features/MODEL_REGISTRY.md`](../../docs/features/MODEL_REGISTRY.md) for the schema, endpoints, validation rules, migration command, and authorization behavior.

## Quick Start Guide

**Prerequisites:**
* Docker Desktop (installed and running)
* Git

### 1. Navigate to the Directory
Since this is part of the main monorepo, you must first move into the backend folder (from repo root: `Caipo-FloLabs`):
```bash
cd flobrain-core/backend
```
Or from `flobrain-core`: `cd backend`. All `docker compose` commands must be run from this `backend/` directory.
### 2. First-Time Setup (Build & Run)
- To download the dependencies, build the containers, and start the app` for the first time`, run:
or 
- Rebuild (Maintenance): Run this only if you added a new library to requirements.txt or changed the Dockerfile

```bash
docker compose up --build 
```
What this does: Pulls the Postgres image, installs Python requirements, and starts the Django server.
Success: You will see `Watching for file changes with StatReloader in the terminal.`

#### Verify: Open http://localhost:8000 in your browser.

### 3. If you have already built the image once, you just need to start it:
Start the Server

```bash 
docker compose up
``` 

### 4. Running Django Commands
`⚠️ Important Rule: The containers must be running (docker compose up) for these commands to work. We use exec to send commands into the running Linux container.
`
```bash
docker compose exec web python manage.py "any command"
# examples 
docker compose exec web python manage.py makemigrations
docker compose exec web python manage.py migrate
```

### 5. Database Access (PostgreSQL)
`⚠️ Important Rule:: The database container (db) must be running.`

Connect directly to the database inside the container:

Bash
```bash
docker compose exec db psql -U flo_user -d flobrain_db
```
- some commands 
   - List tables: \dt
   - any sql query(select * from users_table;)
   - Quit: \q

### 6. Troubleshooting & Reset
"I broke the database / I want a fresh start"
If you want to delete the database volume and start completely fresh (WARNING: This deletes all data):

```bash
docker compose down -v
docker compose up --build
``` 
"Port is already allocated"
If you see an error about port 5432 or 8000 being in use, make sure you don't have another Postgres instance or Django server running on your machine.

### 7. Running without Docker (local venv)
If you run Django on your machine (e.g. `python manage.py runserver`) instead of in Docker:

1. **Install dependencies** (note: file is `requirements.txt` and you need the `-r` flag):
   ```bash
   cd backend
   pip install -r requirements.txt
   ```
   *(Wrong: `pip install requirments.txt` — that tries to install a package named "requirments.txt".)*

2. **PostgreSQL** must be running locally, and in `flobrain/settings.py` (or via env) set `DB_HOST=localhost` (or `127.0.0.1`). Otherwise you'll see `Error loading psycopg2 or psycopg module` if the driver isn't installed, or connection errors if Postgres isn't running.

**Recommended:** Use Docker (`docker compose up`) so Postgres and the app run together without local installs.
