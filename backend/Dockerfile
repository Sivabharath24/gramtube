# Gramtube Backend Dockerfile
FROM python:3.11-slim

# Install ffmpeg (required by yt-dlp for merging streams, audio extraction, and trimming)
# and curl for container healthcheck, plus Deno & Node 22 for yt-dlp YouTube JS extraction (EJS)
RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg curl && \
    rm -rf /var/lib/apt/lists/*

COPY --from=denoland/deno:bin /deno /usr/local/bin/deno
COPY --from=node:22-slim /usr/local/bin/node /usr/local/bin/node

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Ensure temp and persistent data directories exist
RUN mkdir -p /tmp/gramtube /app/data

ENV GRAMTUBE_TEMP_DIR=/tmp/gramtube \
    GRAMTUBE_DATA_DIR=/app/data \
    PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
