# FloBrain backend image. One image, three roles (pick with the ECS command):
#   web (default):  daphne ASGI server: HTTP + WebSockets (Django Channels)
#   worker:         celery -A flobrain worker --loglevel=info
#   scheduler:      celery -A flobrain beat --loglevel=info --schedule /tmp/celerybeat-schedule
# Migrations run as a one-off task with the same image:
#   python manage.py migrate --noinput
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# postgresql-client: pg_dump / psql for operators; nothing at runtime needs more.
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/
RUN pip install -r requirements.txt

COPY . /app/

# Run as an unprivileged user. MEDIA_ROOT must be writable when uploads are
# stored on local disk (development); production should use S3 (see README).
RUN useradd --system --uid 10001 --home-dir /app flobrain \
    && mkdir -p /app/media \
    && chown -R flobrain:flobrain /app/media
USER flobrain

EXPOSE 8000

# Container-level probe; the ALB target group should use /healthz/ too.
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz/', timeout=4).status == 200 else 1)"

# --proxy-headers: trust X-Forwarded-For/Proto from the ALB for client IPs.
CMD ["daphne", "--bind", "0.0.0.0", "--port", "8000", "--proxy-headers", "flobrain.asgi:application"]
