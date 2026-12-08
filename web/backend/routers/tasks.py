"""Task inventory, full anatomy, and clean zip download."""

from __future__ import annotations

import io
import zipfile

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from ..config import task_dir
from ..services import task_reader

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("")
async def list_tasks():
    return {"tasks": task_reader.list_tasks(), "count": len(task_reader.list_tasks())}


@router.get("/{task_id}")
async def get_task(task_id: str):
    try:
        return task_reader.task_detail(task_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{task_id}/download")
async def download_task(task_id: str):
    try:
        directory = task_dir(task_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(directory.rglob("*")):
            if not path.is_file():
                continue
            archive.write(path, arcname=f"{task_id}/{path.relative_to(directory).as_posix()}")
    buffer.seek(0)
    headers = {"Content-Disposition": f'attachment; filename="{task_id}.zip"'}
    return StreamingResponse(buffer, media_type="application/zip", headers=headers)
