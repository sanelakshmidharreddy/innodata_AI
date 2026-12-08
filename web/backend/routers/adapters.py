"""Adapter registry, blueprint metadata, and dataset manifest."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from fastapi import APIRouter

from factory.planner import CLICK_SUBSYSTEM_BLUEPRINTS

from ..config import FACTORY_PKG, GENERATED_TASKS, ROOT

router = APIRouter(prefix="/api/adapters", tags=["adapters"])

_META = re.compile(r'^\s{4}(name|repo_slug|language|license_id|test_runner)\s*=\s*"([^"]+)"', re.MULTILINE)

_ADAPTER_FILES = {
    "python_click.py": {"class": "PythonClickAdapter", "live": True},
    "ts_zod.py": {"class": "TypeScriptZodAdapter", "live": False},
    "cpp_jsoncpp.py": {"class": "CppJsonCppAdapter", "live": False},
}


@router.get("")
async def adapters():
    entries = []
    for filename, info in _ADAPTER_FILES.items():
        path = FACTORY_PKG / "adapters" / filename
        source = path.read_text(encoding="utf-8") if path.is_file() else ""
        meta = {key: value for key, value in _META.findall(source)}
        entries.append(
            {
                "filename": filename,
                "class_name": info["class"],
                "live": info["live"],
                "name": meta.get("name"),
                "repo_slug": meta.get("repo_slug"),
                "language": meta.get("language"),
                "license_id": meta.get("license_id"),
                "test_runner": meta.get("test_runner"),
                "source": source,
                "source_bytes": len(source.encode("utf-8")),
            }
        )
    dataset_path = GENERATED_TASKS / "dataset.toml"
    dataset_raw = dataset_path.read_text(encoding="utf-8") if dataset_path.is_file() else ""
    try:
        dataset_parsed = tomllib.loads(dataset_raw) if dataset_raw else {}
    except tomllib.TOMLDecodeError:
        dataset_parsed = {}
    base_contract = (FACTORY_PKG / "adapters" / "base.py").read_text(encoding="utf-8")
    return {
        "adapters": entries,
        "contract": {"filename": "base.py", "source": base_contract},
        "dataset": {"raw": dataset_raw, "parsed": dataset_parsed},
        "blueprints": [
            {
                "task_id": bp.task_id,
                "subsystem": bp.subsystem,
                "title": bp.title,
                "target_files": bp.target_files,
                "primary_behavior": bp.primary_behavior,
                "required_public_api": bp.required_public_api,
                "edge_cases": bp.edge_cases,
                "traceability_keywords": bp.traceability_keywords,
            }
            for bp in CLICK_SUBSYSTEM_BLUEPRINTS
        ],
        "repositories": [
            {
                "slug": "pallets/click",
                "url": "https://github.com/pallets/click",
                "language": "Python",
                "runner": "pytest",
                "ref": "8.5.1",
                "live": True,
            },
            {
                "slug": "colinhacks/zod",
                "url": "https://github.com/colinhacks/zod",
                "language": "TypeScript",
                "runner": "vitest",
                "ref": "main",
                "live": False,
            },
            {
                "slug": "open-source-parsers/jsoncpp",
                "url": "https://github.com/open-source-parsers/jsoncpp",
                "language": "C++",
                "runner": "ctest",
                "ref": "master",
                "live": False,
            },
        ],
    }
