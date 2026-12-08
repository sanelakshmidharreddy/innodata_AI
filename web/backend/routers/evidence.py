"""Evidence endpoints: telemetry, diversity, mutations, validation, raw logs."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

from ..config import EVIDENCE, ROOT
from ..services import task_reader

router = APIRouter(prefix="/api/evidence", tags=["evidence"])


@router.get("/telemetry")
async def telemetry():
    return task_reader.telemetry()


@router.get("/diversity")
async def diversity():
    return task_reader.diversity_payload()


@router.get("/mutations")
async def mutations():
    return task_reader.mutations()


@router.get("/validation")
async def validation():
    path = EVIDENCE / "validation_report.md"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="validation_report.md not found")
    return {"path": "evidence/validation_report.md", "markdown": path.read_text(encoding="utf-8")}


@router.get("/index")
async def index():
    return {"files": task_reader.evidence_index()}


@router.get("/logs")
async def logs(
    task_id: str | None = Query(None),
    kind: str | None = Query(None, pattern="^(nop|oracle)$"),
    q: str | None = Query(None),
    limit: int = Query(400, ge=1, le=2000),
):
    files = task_reader.list_log_files(task_id=task_id, kind=kind, query=q, limit=limit)
    return {"files": files, "count": len(files)}


@router.get("/logs/{log_path:path}")
async def read_log(log_path: str):
    try:
        return task_reader.read_log(log_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"Log not found: {log_path}") from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
