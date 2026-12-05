from __future__ import annotations

import hmac
from fastapi import HTTPException, Request

from .config import settings


def require_admin(request: Request) -> None:
    """
    Protect sensitive admin actions (cookies, settings, yt-dlp upgrades, history deletion)
    when GRAMTUBE_ADMIN_TOKEN is configured for public deployments.
    When GRAMTUBE_ADMIN_TOKEN is empty/unset, local personal usage works without a token.
    """
    expected = settings.admin_token.strip()
    if not expected:
        return
    provided = request.headers.get("x-admin-token", "").strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(
            status_code=401,
            detail="Admin token required for this action.",
        )
