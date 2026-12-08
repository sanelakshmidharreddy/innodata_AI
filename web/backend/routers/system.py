"""Health + aggregate overview endpoints."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Query

from ..services import system_health, task_reader

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
async def health(refresh: bool = Query(False, description="Bypass the short probe cache")):
    return await asyncio.to_thread(system_health.get_health, refresh)


@router.get("/overview")
async def overview():
    return await asyncio.to_thread(task_reader.overview)
