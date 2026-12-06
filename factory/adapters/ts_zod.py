"""Pluggable RepoAdapter scaffold for colinhacks/zod (TypeScript / vitest)."""

from __future__ import annotations

from pathlib import Path

from factory.adapters.base import Mutant, RepoAdapter, RepoIndex, SymbolInfo


class TypeScriptZodAdapter(RepoAdapter):
    """Documented pluggable adapter scaffold for colinhacks/zod (Track 1 permitted repo)."""

    name = "ts-zod"
    repo_slug = "colinhacks/zod"
    language = "typescript"
    license_id = "MIT"
    test_runner = "vitest"

    def analyze(self, repo_dir: Path, base_commit: str) -> RepoIndex:
        """Index TypeScript modules under packages/ or src/ via lightweight symbol scan."""
        index = RepoIndex(
            repo_name=self.repo_slug,
            language=self.language,
            base_commit=base_commit,
        )
        for ts_file in sorted(repo_dir.rglob("*.ts")):
            if "node_modules" in ts_file.parts or ts_file.name.endswith(".d.ts"):
                continue
            rel = ts_file.relative_to(repo_dir).as_posix()
            if rel.endswith(".test.ts"):
                index.test_files.append(rel)
            else:
                index.modules[ts_file.stem] = rel
                index.symbols.append(
                    SymbolInfo(module=ts_file.stem, file_path=rel, kind="module", name=ts_file.stem)
                )
        return index

    def collect_baseline_tests(self, repo_dir: Path) -> list[str]:
        return sorted(
            p.relative_to(repo_dir).as_posix()
            for p in repo_dir.rglob("*.test.ts")
            if "node_modules" not in p.parts
        )

    def build_dockerfile(self, base_commit: str, repo_url: str) -> str:
        clean_url = repo_url.rstrip("/")
        if not clean_url.endswith(".git"):
            clean_url += ".git"
        return (
            "FROM node:22-slim\n\n"
            "RUN apt-get update && apt-get install -y --no-install-recommends git && \\\n"
            "    rm -rf /var/lib/apt/lists/* && corepack enable\n\n"
            "WORKDIR /app\n\n"
            f"RUN git clone {clean_url} /app && git checkout {base_commit}\n\n"
            "RUN pnpm install --frozen-lockfile && pnpm build\n"
        )

    def build_grader_files(self, task_id: str, test_filename: str) -> dict[str, str]:
        return {
            "test.sh": (
                "#!/bin/bash\n"
                "mkdir -p /logs/verifier\n"
                "npx vitest run --reporter=json --outputFile=/tmp/vitest.json\n"
            ),
            "grade.py": f"# Scaffold grader for {task_id} ({test_filename})\n",
        }

    def mutate_patch(
        self,
        base_repo_dir: Path,
        patch_text: str,
        max_mutants: int = 3,
    ) -> list[Mutant]:
        raise NotImplementedError(
            "TypeScript AST mutation is scaffolded only; pallets/click is the active live target."
        )
