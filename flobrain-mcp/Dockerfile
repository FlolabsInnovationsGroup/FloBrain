FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLOBRAIN_MCP_HOST=0.0.0.0 \
    FLOBRAIN_MCP_PORT=8765 \
    FLOBRAIN_MCP_DATA_DIR=/data

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY flobrain_mcp ./flobrain_mcp

RUN useradd --system --uid 10001 --no-create-home gateway \
    && mkdir /data \
    && chown gateway /data
USER gateway
VOLUME /data

EXPOSE 8765

# http.client ignores proxy variables, which urllib would use even for 127.0.0.1.
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import http.client, os, sys; c = http.client.HTTPConnection('127.0.0.1', int(os.environ['FLOBRAIN_MCP_PORT']), timeout=4); c.request('GET', '/healthz'); sys.exit(c.getresponse().status != 200)"]

CMD ["python", "-m", "flobrain_mcp"]
