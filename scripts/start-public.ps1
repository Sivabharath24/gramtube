# Start Gramtube locally and expose it on a live Cloudflare Quick Tunnel
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

if (-not $env:GRAMTUBE_ADMIN_TOKEN) {
  Write-Host "TIP: Set `$env:GRAMTUBE_ADMIN_TOKEN before running to lock Settings on the public URL." -ForegroundColor Yellow
}

$backend = Start-Process -PassThru -NoNewWindow -FilePath "$Root\backend\.venv\Scripts\python.exe" -ArgumentList "-m uvicorn app.main:app --host 127.0.0.1 --port 8000" -WorkingDirectory "$Root\backend"
$frontend = Start-Process -PassThru -NoNewWindow -FilePath "npm.cmd" -ArgumentList "run start" -WorkingDirectory "$Root\frontend"
$proxy = Start-Process -PassThru -NoNewWindow -FilePath "node" -ArgumentList "$Root\scripts\local-proxy.mjs" -WorkingDirectory $Root

Write-Host "Local URL: http://127.0.0.1:8080" -ForegroundColor Green
Write-Host "Starting Cloudflare Tunnel (press Ctrl+C to stop)..." -ForegroundColor Cyan

try {
  cloudflared tunnel --url http://127.0.0.1:8080
} finally {
  Stop-Process -Id $proxy.Id -ErrorAction SilentlyContinue
  Stop-Process -Id $frontend.Id -ErrorAction SilentlyContinue
  Stop-Process -Id $backend.Id -ErrorAction SilentlyContinue
}
