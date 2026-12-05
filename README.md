# gramtube

A minimal, ad-free **YouTube** and **Instagram** downloader styled like a printed thermal receipt—built with Next.js (App Router), Tailwind CSS, Framer Motion, FastAPI, `yt-dlp`, and `ffmpeg`.

## Features

- **Receipt UI**: Narrow `640px` paper slip (`#f2efe9` light mode default / `#0e0e0e` dark mode) with signal-orange (`#ff5a1f`) accents, `JetBrains Mono` typography, halftone B&W thumbnails (color on hover), dotted-leader format rows, inline codec toggles, checkbox extras, and a deterministic barcode footer.
- **YouTube**: Videos up to 4K HDR, `H.264` / `VP9` / `AV1` codec switches, `★ pick` recommendation, audio extraction (`MP3 320/192/128`, `M4A`, `Opus`), playlists with `[x]` selection, optional clip trimming, thumbnails, and SRT subtitles.
- **Instagram**: Reels, posts, multi-slide carousels (individual downloads + `download all as zip`), and stories (with `cookies.txt`).
- **Print Queue & History**: Async job queue (max 3 concurrent downloads) with SSE block-character progress bar (`[████████████████] 100%`), rotated `PAID` stamp, SQLite receipt spike history (`/history`), and 30-minute auto-cleanup of `/tmp/gramtube`.
- **Settings & Safety**: Local `cookies.txt` management (never exposed or logged), default quality & filename template, one-click `yt-dlp` upgrade, per-IP rate limiting, and strict URL validation (`youtube.com`, `youtu.be`, `instagram.com`).

---

## Run with Docker Compose (Recommended)

Docker Compose installs `ffmpeg`, `nodejs` (for YouTube JS extraction), Python dependencies, and builds the Next.js frontend automatically.

```bash
docker compose up --build -d
```

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000 (`GET /api/health`)

---

## Run Locally Without Docker

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

> `imageio-ffmpeg` is included in `requirements.txt` as an automatic fallback when `ffmpeg` is not installed globally on your `PATH`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000.

---

## Hosting

Because the backend requires a persistent Python process with `ffmpeg`, `nodejs`, `/tmp/gramtube` storage, SSE streams, and SQLite (`backend/data/gramtube.db`), deploy **both** services:

### Option A: Single VPS with Docker Compose + Caddy (Recommended for Public + Personal Use)
1. Clone this repository on an Ubuntu VPS (`git clone https://github.com/Sivabharath24/gramtube.git && cd gramtube`).
2. Copy `.env.example` to `.env` and set your domain + a strong `GRAMTUBE_ADMIN_TOKEN`:
   ```bash
   cp .env.example .env
   nano .env
   ```
3. Start the full stack (backend, frontend, and Caddy with automatic HTTPS):
   ```bash
   docker compose -f docker-compose.prod.yml up -d --build
   ```
4. Open **Settings** on your domain, enter your `GRAMTUBE_ADMIN_TOKEN` under **00. ADMIN ACCESS**, and upload a secondary/burner `cookies.txt` if needed.

### Option B: PaaS (Railway / Render / Fly.io)
- **Backend**: Deploy `backend/` via `backend/Dockerfile`, mount a persistent disk at `/app/data`, and set `GRAMTUBE_CORS_ORIGINS`.
- **Frontend**: Deploy `frontend/` with `NEXT_PUBLIC_API_URL` pointing to your backend URL.

### Option C: Instant Public URL from Your PC (Cloudflare Tunnel)
With [cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/) installed, run:
```powershell
$env:GRAMTUBE_ADMIN_TOKEN = "your-secret-token"
.\scripts\start-public.ps1
```
This starts the backend, production frontend, a unified reverse proxy on `127.0.0.1:8080`, and a live `https://*.trycloudflare.com` URL.

### Option D: 100% Free (No Credit Card) — GitHub Pages + Hugging Face Spaces
1. **Enable GitHub Pages**:
   - In your GitHub repo **Settings → Pages**, set **Source** to **GitHub Actions**.
   - [pages.yml](.github/workflows/pages.yml) builds `frontend/` automatically and publishes to `https://sivabharath24.github.io/gramtube/`.
2. **Deploy Backend on Hugging Face Spaces (Free Docker SDK)**:
   - Create a free Space at https://huggingface.co/new-space → select **Docker** (Blank).
   - Upload `backend/` (renaming `Dockerfile.hf` to `Dockerfile`) or sync from GitHub, and add a Space Secret `GRAMTUBE_ADMIN_TOKEN`.
   - Copy your Space URL (e.g. `https://yourname-gramtube-api.hf.space`).
3. **Connect Frontend to Backend**:
   - In GitHub repo **Settings → Secrets and variables → Actions → Variables**, add `NEXT_PUBLIC_API_URL` = your Space URL and re-run the **Deploy Gramtube Frontend to GitHub Pages** workflow (or paste it in **Settings → 04. BACKEND API URL** in the UI).

> **Note:** Cloud/datacenter IPs often trigger YouTube/Instagram bot checks. Upload a Netscape-format `cookies.txt` in **Settings** and keep public deployments behind authentication (e.g., Cloudflare Access or reverse-proxy basic auth).

---

## Exporting `cookies.txt` & Updating `yt-dlp`

- **Cookies**: Export Netscape-format cookies from your browser (e.g. *Get cookies.txt LOCALLY*) and upload via **Settings → 01. COOKIES.TXT**. For ephemeral cloud hosts like Render Free, set `GRAMTUBE_COOKIES_B64` (base64-encoded `cookies.txt`) in your Render Environment Variables so cookies persist across restarts.
- **Update yt-dlp**: Click **update yt-dlp** in **Settings**, or run `pip install --upgrade yt-dlp` (`docker compose exec backend pip install --upgrade yt-dlp && docker compose restart backend`).

---

## Tests

```bash
cd backend
pytest -v
```
