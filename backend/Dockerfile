# Gramtube Backend Dockerfile
FROM python:3.11-slim

# Install ffmpeg (required by yt-dlp for merging streams, audio extraction, and trimming),
# nodejs (for yt-dlp YouTube JS extraction), and curl for container healthcheck
RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg nodejs curl && \
    rm -rf /var/lib/apt/lists/*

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
