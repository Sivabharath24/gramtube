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

# Install Rust YouTube PO-Token provider (bgutil-pot) + yt-dlp plugin into site-packages
RUN ARCH=$(uname -m) && \
    curl -fsSL -o /usr/local/bin/bgutil-pot \
      "https://github.com/jim60105/bgutil-ytdlp-pot-provider-rs/releases/download/v0.8.1/bgutil-pot-linux-${ARCH}" && \
    chmod +x /usr/local/bin/bgutil-pot && \
    curl -fsSL -o /tmp/bgutil-plugin.zip \
      "https://github.com/jim60105/bgutil-ytdlp-pot-provider-rs/releases/download/v0.8.1/bgutil-ytdlp-pot-provider-rs.zip" && \
    SITE_PKG=$(python -c "import site; print(site.getsitepackages()[0])") && \
    python -m zipfile -e /tmp/bgutil-plugin.zip "${SITE_PKG}" && \
    rm -f /tmp/bgutil-plugin.zip

COPY app ./app

# Ensure temp, cache, and persistent data directories exist
RUN mkdir -p /tmp/gramtube /tmp/gramtube-cache /app/data

ENV GRAMTUBE_TEMP_DIR=/tmp/gramtube \
    GRAMTUBE_DATA_DIR=/app/data \
    XDG_CACHE_HOME=/tmp/gramtube-cache \
    PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
