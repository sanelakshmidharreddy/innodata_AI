"""Pluggable RepoAdapter scaffold for open-source-parsers/jsoncpp (C++ / CMake / ctest)."""

from __future__ import annotations

from pathlib import Path

from factory.adapters.base import Mutant, RepoAdapter, RepoIndex, SymbolInfo


class CppJsonCppAdapter(RepoAdapter):
    """Documented pluggable adapter scaffold for open-source-parsers/jsoncpp."""

    name = "cpp-jsoncpp"
    repo_slug = "open-source-parsers/jsoncpp"
    language = "cpp"
    license_id = "MIT"
    test_runner = "ctest"

    def analyze(self, repo_dir: Path, base_commit: str) -> RepoIndex:
        index = RepoIndex(
            repo_name=self.repo_slug,
            language=self.language,
            base_commit=base_commit,
        )
        for cpp_file in sorted(repo_dir.rglob("*")):
            if cpp_file.suffix in {".h", ".hpp", ".cpp", ".cc"} and "build" not in cpp_file.parts:
                rel = cpp_file.relative_to(repo_dir).as_posix()
                if "test" in rel.lower():
                    index.test_files.append(rel)
                else:
                    index.modules[cpp_file.stem] = rel
                    index.symbols.append(
                        SymbolInfo(module=cpp_file.stem, file_path=rel, kind="file", name=cpp_file.stem)
                    )
        return index

    def collect_baseline_tests(self, repo_dir: Path) -> list[str]:
        return sorted(
            p.relative_to(repo_dir).as_posix()
            for p in repo_dir.rglob("*.cpp")
            if "test" in p.as_posix().lower()
        )

    def build_dockerfile(self, base_commit: str, repo_url: str) -> str:
        clean_url = repo_url.rstrip("/")
        if not clean_url.endswith(".git"):
            clean_url += ".git"
        return (
            "FROM gcc:13-bookworm\n\n"
            "RUN apt-get update && apt-get install -y --no-install-recommends git cmake && \\\n"
            "    rm -rf /var/lib/apt/lists/*\n\n"
            "WORKDIR /app\n\n"
            f"RUN git clone {clean_url} /app && git checkout {base_commit}\n\n"
            "RUN cmake -B build -DBUILD_TESTING=ON && cmake --build build -j\n"
        )

    def build_grader_files(self, task_id: str, test_filename: str) -> dict[str, str]:
        return {
            "test.sh": (
                "#!/bin/bash\n"
                "mkdir -p /logs/verifier\n"
                "ctest --test-dir /app/build --output-on-failure\n"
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
            "C++ AST mutation is scaffolded only; pallets/click is the active live target."
        )
