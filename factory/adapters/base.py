"""Language-agnostic abstract base class for Track 1 repository adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class SymbolInfo:
    """Indexed class or function symbol extracted from repository AST."""

    module: str
    file_path: str
    kind: str  # "class" | "function"
    name: str
    bases: list[str] = field(default_factory=list)
    params: list[str] = field(default_factory=list)
    methods: dict[str, list[str]] = field(default_factory=dict)


@dataclass
class RepoIndex:
    """Structural AST/symbol index of a repository at base_commit."""

    repo_name: str
    language: str
    base_commit: str
    modules: dict[str, str] = field(default_factory=dict)  # module -> rel_path
    symbols: list[SymbolInfo] = field(default_factory=list)
    exports: list[str] = field(default_factory=list)
    test_files: list[str] = field(default_factory=list)

    def has_class(self, class_name: str) -> bool:
        return any(s.kind == "class" and s.name == class_name for s in self.symbols)

    def has_function(self, func_name: str) -> bool:
        return any(s.kind == "function" and s.name == func_name for s in self.symbols)

    def has_method(self, class_name: str, method_name: str) -> bool:
        return any(
            s.kind == "class" and s.name == class_name and method_name in s.methods
            for s in self.symbols
        )

    def has_param(self, symbol_name: str, param_name: str, method_name: str | None = None) -> bool:
        for s in self.symbols:
            if s.name == symbol_name:
                if method_name and method_name in s.methods:
                    return param_name in s.methods[method_name]
                if param_name in s.params:
                    return True
        return False

    def has_export(self, name: str) -> bool:
        return name in self.exports

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "repo_name": self.repo_name,
            "language": self.language,
            "base_commit": self.base_commit,
            "module_count": len(self.modules),
            "symbol_count": len(self.symbols),
            "exports": sorted(self.exports),
            "test_file_count": len(self.test_files),
        }


@dataclass
class Mutant:
    """Single deliberately broken code mutant for closed-loop test hardening."""

    mutant_id: str
    file_path: str
    operator: str
    description: str
    diff_text: str
    mutated_files: dict[str, str]


class RepoAdapter(ABC):
    """Universal RepoAdapter contract across Python, TypeScript, and C++ repos."""

    name: str
    repo_slug: str
    language: str
    license_id: str
    test_runner: str

    @abstractmethod
    def analyze(self, repo_dir: Path, base_commit: str) -> RepoIndex:
        """Parse source structure into a language-agnostic RepoIndex."""

    @abstractmethod
    def collect_baseline_tests(self, repo_dir: Path) -> list[str]:
        """Return verified baseline test node IDs in deterministic execution order."""

    @abstractmethod
    def build_dockerfile(self, base_commit: str, repo_url: str) -> str:
        """Render the Harbor environment/Dockerfile starting cleanly at base_commit."""

    @abstractmethod
    def build_grader_files(self, task_id: str, test_filename: str) -> dict[str, str]:
        """Return test runner scripts (e.g., test.sh, grade.py) implementing piecewise reward."""

    @abstractmethod
    def mutate_patch(
        self,
        base_repo_dir: Path,
        patch_text: str,
        max_mutants: int = 3,
    ) -> list[Mutant]:
        """Generate up to max_mutants non-trivial mutants scoped to newly added/changed code."""
