"""Repository adapter registry."""

from __future__ import annotations

from factory.adapters.base import Mutant, RepoAdapter, RepoIndex
from factory.adapters.cpp_jsoncpp import CppJsonCppAdapter
from factory.adapters.python_click import PythonClickAdapter
from factory.adapters.ts_zod import TypeScriptZodAdapter

__all__ = [
    "Mutant",
    "RepoAdapter",
    "RepoIndex",
    "PythonClickAdapter",
    "TypeScriptZodAdapter",
    "CppJsonCppAdapter",
    "get_adapter",
]


def get_adapter(repo_url: str) -> RepoAdapter:
    """Resolve the matching RepoAdapter for a permitted hackathon repository URL."""
    norm = repo_url.lower().rstrip("/").removesuffix(".git")
    if "pallets/click" in norm:
        return PythonClickAdapter()
    if "colinhacks/zod" in norm:
        return TypeScriptZodAdapter()
    if "open-source-parsers/jsoncpp" in norm:
        return CppJsonCppAdapter()
    raise ValueError(
        f"Unsupported repository {repo_url!r}. Permitted repositories are: "
        "pallets/click, colinhacks/zod, open-source-parsers/jsoncpp."
    )
