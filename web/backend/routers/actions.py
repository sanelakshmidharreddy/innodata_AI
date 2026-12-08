"""Interactive action endpoints. Every one launches a real subprocess job."""

from __future__ import annotations

import sys
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..config import ALLOWED_PROVIDERS, ROOT, RUNTIME, TARGET_REF, TARGET_REPOSITORY, task_dir
from ..services import actions, task_reader
from ..services.job_manager import manager

router = APIRouter(prefix="/api/actions", tags=["actions"])


class FactoryRunRequest(BaseModel):
    tasks: list[str] = Field(default_factory=list)
    provider: str = "auto"
    include_mutation: bool = True
    max_retries: int = Field(3, ge=1, le=5)
    repo: str = TARGET_REPOSITORY
    ref: str = TARGET_REF


class HarborLintRequest(BaseModel):
    task_id: str


class HarborRunRequest(BaseModel):
    task_id: str
    agent: Literal["nop", "oracle"]


class HarborLintBatchRequest(BaseModel):
    task_ids: list[str] = Field(default_factory=list)


class MutationRunRequest(BaseModel):
    task_id: str


class SpecAuditRequest(BaseModel):
    task_ids: list[str] = Field(default_factory=list)


def _validate_tasks(task_ids: list[str]) -> list[str]:
    if not task_ids:
        return []
    known = set(task_reader._task_ids())
    cleaned = []
    for task_id in task_ids:
        if task_id not in known:
            raise HTTPException(status_code=400, detail=f"Unknown task: {task_id}")
        cleaned.append(task_id)
    return cleaned


@router.post("/factory/run")
async def run_factory(payload: FactoryRunRequest):
    selected = _validate_tasks(payload.tasks)
    if payload.provider not in ALLOWED_PROVIDERS:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {payload.provider}")
    job_id = manager.new_id()
    # Scratch output only: certified packages in generated_tasks/ are never touched.
    output_dir = RUNTIME / "factory" / job_id
    try:
        command = actions.factory_command(
            task_ids=selected,
            provider=payload.provider,
            include_mutation=payload.include_mutation,
            output_dir=output_dir,
            repo=payload.repo,
            ref=payload.ref,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    command.extend(["--max-retries", str(payload.max_retries)])
    job = manager.create(
        job_id=job_id,
        kind="factory",
        title="Factory pipeline run",
        command=command,
        cwd=ROOT,
        result_parser=actions.parse_factory_job,
        env_extra={"PYTHONPATH": str(ROOT)},
        meta={
            "output_dir": str(output_dir),
            "tasks": selected,
            "provider": payload.provider,
            "include_mutation": payload.include_mutation,
            "max_retries": payload.max_retries,
            "scratch": True,
        },
    )
    return {"job": job}


@router.post("/harbor/lint")
async def harbor_lint(payload: HarborLintRequest):
    try:
        task_dir(payload.task_id)
        command = actions.harbor_lint_command(payload.task_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:  # Harbor CLI resolution failures
        raise HTTPException(status_code=503, detail=f"Harbor CLI unavailable: {exc}") from exc
    job = manager.create(
        kind="harbor_lint",
        title=f"harbor lint · {payload.task_id}",
        command=command,
        cwd=ROOT,
        meta={"task_id": payload.task_id},
    )
    return {"job": job, "command": command}


@router.post("/harbor/lint-batch")
async def harbor_lint_batch(payload: HarborLintBatchRequest):
    selected = _validate_tasks(payload.task_ids) or task_reader._task_ids()
    if not selected:
        raise HTTPException(status_code=400, detail="No generated tasks available for batch lint")
    command = [sys.executable, "-m", "web.backend.services.batch_runner", *selected]
    job = manager.create(
        kind="harbor_lint_batch",
        title=f"harbor lint · {len(selected)} task batch",
        command=command,
        cwd=ROOT,
        env_extra={"PYTHONPATH": str(ROOT)},
        meta={"task_ids": selected},
    )
    return {"job": job, "command": command}


@router.post("/harbor/run")
async def harbor_run(payload: HarborRunRequest):
    try:
        task_dir(payload.task_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    job_id = manager.new_id()
    output_dir = RUNTIME / "harbor" / job_id
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        command = actions.harbor_run_command(payload.task_id, payload.agent, output_dir)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=f"Harbor CLI unavailable: {exc}") from exc
    job = manager.create(
        job_id=job_id,
        kind="harbor_run",
        title=f"harbor run · {payload.task_id} · {payload.agent}",
        command=command,
        cwd=ROOT,
        result_parser=actions.parse_harbor_job,
        meta={
            "task_id": payload.task_id,
            "agent": payload.agent,
            "output_dir": str(output_dir),
        },
    )
    return {"job": job, "command": command}


@router.post("/mutation/run")
async def mutation_run(payload: MutationRunRequest):
    job_id = manager.new_id()
    try:
        command = actions.mutation_command(
            payload.task_id, f"web-mut-{payload.task_id}-{job_id[-6:]}".lower()
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    job = manager.create(
        job_id=job_id,
        kind="mutation",
        title=f"mutation audit · {payload.task_id}",
        command=command,
        cwd=ROOT,
        result_parser=actions.parse_mutation_job,
        env_extra={"PYTHONPATH": str(ROOT)},
        meta={"task_id": payload.task_id},
    )
    return {"job": job, "command": command}


@router.post("/spec-audit")
async def run_spec_audit(payload: SpecAuditRequest):
    selected = _validate_tasks(payload.task_ids)
    try:
        return actions.spec_audit(selected or None)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
