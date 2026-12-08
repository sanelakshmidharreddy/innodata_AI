"""Job inspection, cancellation, and real-time log streaming (WebSocket + SSE)."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse

from ..services.job_manager import manager

router = APIRouter(tags=["jobs"])


@router.get("/api/jobs")
async def list_jobs():
    return {"jobs": manager.list()}


@router.get("/api/jobs/{job_id}")
async def get_job(job_id: str, offset: int = Query(0, ge=0), limit: int = Query(4000, ge=1, le=20000)):
    try:
        return manager.snapshot(job_id, offset=offset, limit=limit)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown job: {job_id}") from exc


@router.post("/api/jobs/{job_id}/cancel")
async def cancel_job(job_id: str):
    try:
        return manager.cancel(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown job: {job_id}") from exc


async def _stream(websocket: WebSocket | None, job_id: str) -> None:
    """Shared pump used by both the WebSocket and SSE transports."""

    async def send(payload: dict) -> None:
        if websocket is not None:
            await websocket.send_text(json.dumps(payload))

    try:
        snapshot = manager.snapshot(job_id, offset=0, limit=20000)
    except KeyError:
        await send({"type": "error", "job_id": job_id, "detail": "unknown job"})
        return

    # Replay buffered history first so a late subscriber never misses output.
    for line in snapshot["lines"]:
        await send({"type": "line", "job_id": job_id, "line": line})
    await send(
        {
            "type": "snapshot",
            "job_id": job_id,
            "status": snapshot["status"],
            "exit_code": snapshot["exit_code"],
            "duration_sec": snapshot["duration_sec"],
            "result": snapshot["result"],
            "last_seq": snapshot["last_seq"],
        }
    )
    if snapshot["status"] in ("succeeded", "failed", "cancelled"):
        await send({"type": "end", "job_id": job_id, "status": snapshot["status"], "result": snapshot["result"]})
        return

    queue = manager.subscribe(job_id)
    try:
        while True:
            try:
                message = await asyncio.wait_for(queue.get(), timeout=15.0)
            except asyncio.TimeoutError:
                await send({"type": "heartbeat", "job_id": job_id})
                continue
            await send(message)
            if message.get("type") == "end":
                break
    finally:
        manager.unsubscribe(job_id, queue)


@router.websocket("/ws/jobs/{job_id}")
async def job_websocket(websocket: WebSocket, job_id: str):
    await websocket.accept()
    try:
        await _stream(websocket, job_id)
    except WebSocketDisconnect:
        pass
    finally:
        try:
            await websocket.close()
        except RuntimeError:
            pass


@router.get("/api/jobs/{job_id}/stream")
async def job_sse(job_id: str, request: Request):
    try:
        manager.snapshot(job_id, offset=0, limit=1)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown job: {job_id}") from exc

    outbox: asyncio.Queue = asyncio.Queue()
    queue = manager.subscribe(job_id)

    async def pump() -> None:
        try:
            snapshot = manager.snapshot(job_id, offset=0, limit=20000)
            for line in snapshot["lines"]:
                await outbox.put({"type": "line", "job_id": job_id, "line": line})
            await outbox.put(
                {
                    "type": "snapshot",
                    "job_id": job_id,
                    "status": snapshot["status"],
                    "exit_code": snapshot["exit_code"],
                    "result": snapshot["result"],
                    "last_seq": snapshot["last_seq"],
                }
            )
            if snapshot["status"] in ("succeeded", "failed", "cancelled"):
                await outbox.put({"type": "end", "job_id": job_id, "status": snapshot["status"]})
                return
            while True:
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    await outbox.put({"type": "heartbeat", "job_id": job_id})
                    continue
                await outbox.put(message)
                if message.get("type") == "end":
                    return
        finally:
            manager.unsubscribe(job_id, queue)

    task = asyncio.create_task(pump())

    async def generator():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    message = await asyncio.wait_for(outbox.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                yield f"data: {json.dumps(message)}\n\n"
                if message.get("type") == "end":
                    break
        finally:
            task.cancel()

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )
