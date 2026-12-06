from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ..db import clear_history, delete_history_entry, list_history
from ..models import HistoryEntry
from ..security import require_admin

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("", response_model=list[HistoryEntry])
async def get_history(_: None = Depends(require_admin)) -> list[HistoryEntry]:
    return await list_history(limit=100)


@router.delete("/{entry_id}")
async def remove_history_entry(
    entry_id: int,
    _: None = Depends(require_admin),
) -> dict[str, bool]:
    deleted = await delete_history_entry(entry_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="History entry not found.")
    return {"ok": True}


@router.delete("")
async def wipe_history(_: None = Depends(require_admin)) -> dict[str, bool]:
    await clear_history()
    return {"ok": True}
