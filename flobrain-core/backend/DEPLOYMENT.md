# Deploying the FloBrain backend (ECS Fargate)

One image, built from this folder's `Dockerfile`. It runs as a non-root user and
serves HTTP and WebSockets with Daphne (ASGI). `runserver` is no longer used.

## Services (same image, different command)

| ECS service | Command | Count |
| --- | --- | --- |
| web | default `CMD` (Daphne on port 8000) | 1 or more behind the ALB |
| worker | `celery -A flobrain worker --loglevel=info` | 1 |
| scheduler | `celery -A flobrain beat --loglevel=info --schedule /tmp/celerybeat-schedule` | exactly 1 |
| migrate (one-off task, before each rollout) | `python manage.py migrate --noinput` | run once |

Do not run migrations from every web task's startup command: several tasks
starting together would race.

## Load balancer

- Target group health check: `GET /healthz/`. It answers 200 whatever the Host
  header or scheme, and does not touch the database or Redis.
- `GET /readyz/` also checks the database (503 if it is down). It is useful for
  monitoring. Don't use it as the ECS health check: a database blip would make
  ECS replace every task.
- WebSockets (`/ws/chat/<room>/`) work through the ALB as they are. Raise the
  ALB idle timeout (e.g. 300 s) so quiet chats are not cut. The client already
  sends pings.

## Required infrastructure

- **PostgreSQL (RDS):** `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASS`.
- **Redis (ElastiCache, same VPC):** needed for V2.
  - Real-time chat. Without Redis the WebSocket handshake fails with HTTP 500.
    REST chat still works, but nothing is pushed live.
  - Celery worker and scheduler, which run:
    - the @FloBrain replies in Flo-Chat
    - text extraction for documents attached to AI chat (that request waits for
      the worker and fails without it)
    - Notion sync, Kimai time sync, and chat-attachment cleanup
  - The shared cache for presence, typing, rate limits and the Notion lock, once
    there is more than one web task.

  Settings: `REDIS_URL` (channel layer, Celery default) and `CACHE_URL` (use a
  different DB number, e.g. `/2`). With TLS (in-transit encryption), use
  `rediss://` and add `?ssl_cert_reqs=required` to `CELERY_BROKER_URL` and
  `CELERY_RESULT_BACKEND`.
- **S3 bucket for uploads:** set `MEDIA_S3_BUCKET` (optionally `MEDIA_S3_PREFIX`
  and `MEDIA_S3_REGION`).
  - Without it, uploads go to the task's disk. On Fargate that disk is lost on
    every deploy and is not shared between tasks.
  - Keep the bucket private with Block Public Access on. Grant the **task role**
    `s3:GetObject`, `s3:PutObject` and `s3:DeleteObject` on `bucket/prefix/*`,
    plus `s3:ListBucket` on the bucket.
  - Files are only ever streamed through authenticated API endpoints.
- MongoDB is **not** needed: no live code path uses it.

## Settings (Secrets Manager / task definition)

Secrets:
- `SECRET_KEY`
- `DB_PASS`
- `CREDENTIAL_ENCRYPTION_KEY`
- `MULTIMODAL_API_KEY`
- `MULTIMODAL_SERVICE_SECRET`
- `NOTION_API_TOKEN`
- `KIMAI_API_TOKEN` (optional; see "Kimai time tracking" below)
- `SMTP_PASS`

Plain settings:
- `DEBUG=False`
- `ALLOWED_HOSTS=<api domain>`. The health checks don't need the ALB's IP added.
- `CORS_ALLOWED_ORIGINS=https://<frontend domain>`. This also allows that origin
  to open WebSockets; override with `WEBSOCKET_ALLOWED_ORIGINS` if needed.
- `CSRF_TRUSTED_ORIGINS=https://<frontend domain>`
- `TRUST_ALB_FORWARDED_PROTO=True`, once the ALB is the only way in. After that,
  you can turn on `SECURE_SSL_REDIRECT`; the health checks are exempt.

- `FRONTEND_URL=https://<frontend domain>`, used in the email confirmation link.
  `SMTP_HOST`/`SMTP_USER`/`SMTP_PASS` must be set, or new users can't confirm
  their email and won't see their Notion data.
- `TRUSTED_PROXY_COUNT=1` (the default when `DEBUG=False`): the ALB is the one
  proxy whose `X-Forwarded-For` is trusted for the per-IP sign-in limit.
- Optional: `THROTTLE_AUTH` (default `20/min` per IP), `LOGIN_MAX_FAILURES` (5)
  and `LOGIN_LOCKOUT_SECONDS` (900), `EMAIL_VERIFICATION_MAX_AGE_SECONDS` (2 days),
  `REFRESH_REUSE_GRACE_SECONDS` (30).

The sign-in lockout and throttles are kept in the Django cache, so all web tasks
must share the Redis cache (`REDIS_URL`), not the per-process memory cache.

`python manage.py check --deploy` lists anything still missing.

## Accounts after the security update (migration `users.0005`)

- Emails are stored lower-case and must be unique ignoring case. If two accounts
  differ only by case, the migration stops with a message and changes nothing:
  merge or rename them in the Django admin and run `migrate` again.
- Accounts that already exist are marked as email-confirmed. New accounts must
  open the emailed link (`/verify-email?token=…`) before Notion tasks, hours and
  masterclasses are linked to them.
- Only `admin` and `team_lead` users can create teams. The migration gives
  `team_lead` to everyone who leads a team today; review that list under
  *User roles* in the Django admin and remove anyone who should not have it.
- Refresh tokens rotate: every `/api/auth/refresh/` returns a new `refresh`
  token and retires the old one. Using a retired one again ends the session.
  Sign-out and password change end the session immediately.
`keys.W001` means users cannot save API keys. `keys.W002` means AI chat calls
will be refused (see below).

## Releasing Flo Cash and recognitions (migration `rewards.0002`)

**Merging to `main` publishes the website by itself** (`vercel-deploy.yml`). The
backend has no deploy workflow in this repository, so it does not follow. Release
the backend first, from the branch to be merged:

1. Build the backend image from the branch.
2. Run the one-off `migrate` task and wait for it to finish.
3. Roll out `web`, then `worker` and `scheduler`.
4. Check that `GET /api/recognitions/` answers 401 without a token. A 404 means
   the old backend is still running.
5. Merge, which publishes the website.

| State | Result |
| --- | --- |
| New database, old backend | Works. The migration only adds a nullable column. |
| New backend, old database | **The wallet, redeeming and recognitions all answer 500.** Never skip step 2. |
| New website, old backend | The wallet works; the Recognition page shows "Not found." and nominations fail. |

Settings, all optional, on `web`:

| Setting | Default | Meaning |
| --- | --- | --- |
| `RECOGNITION_WEEKLY_LIMIT` | `5` | Nominations one person may send per week |
| `RECOGNITION_REQUIRES_APPROVAL` | `True` | Nominations wait for approval in the Django admin |
| `RECOGNITION_FLO_CASH_REWARD` | `0` | Flo Cash paid to the nominator on approval |

After the release:

- Redemptions are approved, fulfilled and rejected with the actions on the
  Redemptions list. Rejecting returns the Flo Cash and the stock. Redemptions
  rejected **before** this release were not refunded: check for them once and add
  an adjustment to the ledger where one is owed.
- Ledger rows can no longer be edited or deleted. Correct a mistake by adding an
  adjustment, which can't take a balance below zero. Balances that are already
  negative are not changed.

To roll back, put back the website first and then the backend, and leave the
migration in place. Reversing it (`migrate rewards 0001`) keeps every ledger row
but forgets which ones were recognition rewards.

## Multimodal service

The backend sends `MULTIMODAL_API_KEY`, and the signed request tokens, **only
over https**. The exceptions are localhost, and a URL the operator marks as a
private network with `MULTIMODAL_ALLOW_HTTP=True` (for example a VPC-internal
address reached over VPC peering or PrivateLink).

With a plain-http public URL, AI chat returns "the AI service connection is not
secure" instead of sending anything, with or without a key, because the prompts
themselves are private. `MULTIMODAL_SERVICE_URL` has no default: with
`DEBUG=False`, `manage.py check` (and so `migrate`) fails with `keys.E003` until
it is set.

## Email (Amazon SES)

Sign-up confirmation codes, password reset codes, calendar reminders and the
contact form are sent over SMTP. Set on `web` and `worker` (reset codes are sent
by the worker):

| Setting | Value | Where |
| --- | --- | --- |
| `SMTP_HOST` | `email-smtp.<region>.amazonaws.com` | Plain setting |
| `SMTP_PORT` | `465` (or `587` with `SMTP_USE_TLS=true`) | Plain setting |
| `SMTP_USER` | SES SMTP username (an access key id, not an email address) | Secrets Manager |
| `SMTP_PASS` | SES SMTP password | Secrets Manager |
| `EMAIL_FROM` | `FloBrain <no-reply@flobrain.ai>`, a verified SES identity | Plain setting |
| `FRONTEND_URL` | `https://www.flobrain.ai`, used in the email links | Plain setting |
| `SALES_EMAIL` | Inbox that receives contact-form messages | Plain setting |
| `SMTP_TIMEOUT_SECONDS` | Default `10` | Optional |
| `EMAIL_CODE_TTL_SECONDS` | How long a sign-up or reset code works; default `600` | Optional |
| `EMAIL_CODE_MAX_ATTEMPTS` | Wrong guesses before a code dies; default `5` | Optional |
| `EMAIL_CODE_RESEND_SECONDS` / `EMAIL_CODE_MAX_PER_HOUR` | Default `60` / `5` codes per address | Optional |

In SES: verify the `flobrain.ai` domain (DKIM records in DNS), add SPF and DMARC
records, create SMTP credentials, and request production access. Until then SES
only delivers to verified addresses.

## Kimai time tracking (optional)

Kimai is the open-source time-tracking engine behind the Flo-Timer. It runs as
its own private ECS service with a MySQL database, and only the FloBrain backend
talks to it. FloBrain keeps the timer and all hours in its own database; the
Celery worker copies each time entry into Kimai in the background. Members never
open Kimai. If Kimai is down or not configured, the timer keeps working and the
sync catches up later (retries after 1, 2, 4 … 128 minutes, plus a sweep every
2 minutes).

```
Website → FloBrain web (ECS) → Redis → Celery worker → Kimai (private ECS) → RDS MySQL
                ↓                  ↑
           PostgreSQL         Scheduler (retry sweep)
```

### Setting up Kimai (one time)

1. **Database:** RDS MySQL 8.x, with a database `kimai` and a user `kimai`, in
   private subnets.
2. **Kimai service:** a separate ECS service running the official image
   `kimai/kimai2:stable` on port 8001, with the settings below. Put Kimai's data
   folder `/opt/kimai/var/data` on EFS so it survives restarts.
3. **Keep it private:** only FloBrain should be able to reach Kimai. Two options:
   - **Recommended:** an internal load balancer with an https certificate.
     FloBrain then uses `https://…`.
   - **Simpler:** ECS Service Connect / Cloud Map over plain http inside the VPC.
     FloBrain then needs `KIMAI_ALLOW_HTTP=true`, because it refuses plain http
     to Kimai otherwise.
4. **Create the API token:** sign in to the Kimai web UI once as the admin, for
   example through an SSM port-forward rather than opening it to the internet.
   Go to Profile → API access and create a token. The account must be a
   **super admin**, because FloBrain creates users and timesheets for members.

| Kimai setting | Value |
| --- | --- |
| `DATABASE_URL` | `mysql://kimai:<password>@<rds-host>:3306/kimai?charset=utf8mb4&serverVersion=8.4.0` (in Secrets Manager) |
| `APP_SECRET` | A long random string (in Secrets Manager) |
| `TRUSTED_HOSTS` | The hostname FloBrain uses to reach Kimai, as a regex, e.g. `^kimai\.internal$`. If it doesn't match, Kimai rejects every request. |
| `ADMINMAIL`, `ADMINPASS` | The first admin account (password in Secrets Manager) |

### FloBrain settings for Kimai

Set these on all three FloBrain services: `web`, `worker` and `scheduler`. The
sync runs in the Celery worker and the retry sweep in the scheduler, and both
need Redis. Without them, entries stay "pending" forever.

| Setting | Value | Where |
| --- | --- | --- |
| `KIMAI_URL` | Kimai's private address, e.g. `https://kimai.internal` | Plain setting |
| `KIMAI_API_TOKEN` | The token from step 4 | Secrets Manager |
| `KIMAI_ALLOW_HTTP` | `true` only for the plain-http option | Plain setting |
| `KIMAI_VERIFY_TLS` | Leave at `true` | Optional |
| `KIMAI_ACTIVITY_ID` | An existing Kimai activity's id; empty means "FloBrain work" is created | Optional |
| `KIMAI_SYNC_INTERVAL_SECONDS` | Default `120` | Optional |
| `KIMAI_TIMEOUT_SECONDS` | Default `10` | Optional |
| `KIMAI_CUSTOMER_COUNTRY` / `KIMAI_CUSTOMER_CURRENCY` | Default `US` / `USD`; used for the Kimai customers it creates | Optional; set to the billing country |
| `REPORT_TIMEZONE` | Where days and weeks are cut for reports, e.g. `Africa/Lagos`; default `UTC` | Time reports |
| `WEEK_START_DAY` | Default `monday` | Time reports |

Leaving `KIMAI_URL` or `KIMAI_API_TOKEN` empty turns Kimai off; the timer keeps
working.

### After deploying

Run these as one-off ECS tasks with the FloBrain image:

1. `python manage.py kimai_sync --check` confirms FloBrain can reach Kimai and
   the token works.
2. `python manage.py kimai_sync --backfill` copies time entries made before
   Kimai was connected.
3. As an admin, open `GET /api/time/kimai/status/`. It should show
   `reachable: true`, and the failed count should stay at 0.

Kimai is licensed AGPL-3.0. Run it unmodified as a separate service, as above,
and get the legal review the time-tracking research asked for before production.

## LiveKit deployment

Configure these environment variables in the AWS ECS task definition or
Secrets Manager:

- `LIVEKIT_URL`: LiveKit server URL.
- `LIVEKIT_API_KEY`: LiveKit API key.
- `LIVEKIT_API_SECRET`: LiveKit API secret. Store as a secret; never expose it
  to the browser or commit it to source control.

The backend issues room-scoped participant tokens valid for 15 minutes.
Clients must request tokens from `POST /api/livekit/token/`.

Request body for a chat room:
`{"chat_room_id": 123}`

Request body for a calendar meeting:
`{"calendar_event_id": 123}`

The LiveKit webhook endpoint is `POST /api/livekit/webhook/`.
Configure the webhook URL in LiveKit Cloud and use the same API credentials.

After changing requirements, rebuild and redeploy the backend image.
