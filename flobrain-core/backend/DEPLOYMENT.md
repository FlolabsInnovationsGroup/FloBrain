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
- `KIMAI_API_TOKEN`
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
