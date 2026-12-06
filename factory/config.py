"""Configuration, Harbor CLI resolution, LF file writing, and multi-provider LLM client."""

from __future__ import annotations

import json
import os
import re
import shutil
import site
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

GEMINI_FALLBACK_MODELS = [
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite-preview",
]

DEFAULT_MODELS = {
    "anthropic": "claude-3-5-sonnet-latest",
    "openai": "gpt-4o-mini",
    "gemini": "gemini-3.6-flash",
    "claude-cli": "claude-cli",
    "gemini-cli": "gemini-cli",
    "codex-cli": "codex-cli",
}


def write_lf_text(path: Path | str, content: str) -> Path:
    """Write UTF-8 text strictly with Unix LF (\\n) line endings."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    with open(target, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(normalized)
    return target


def resolve_harbor_bin() -> str:
    """Resolve the harbor CLI executable from PATH or active Python Scripts dirs."""
    found = shutil.which("harbor")
    if found:
        return found

    candidates: list[Path] = []
    exe_dir = Path(sys.executable).resolve().parent
    candidates.extend(
        [
            exe_dir / "harbor.exe",
            exe_dir / "harbor",
            exe_dir / "Scripts" / "harbor.exe",
            exe_dir / "Scripts" / "harbor",
            exe_dir / "bin" / "harbor",
        ]
    )
    try:
        user_base = Path(site.getuserbase())
        candidates.extend(
            [
                user_base / "Scripts" / "harbor.exe",
                user_base / "Scripts" / "harbor",
                user_base / "bin" / "harbor",
            ]
        )
    except Exception:
        pass

    # Also check Python versioned Roaming Scripts on Windows
    roaming = os.environ.get("APPDATA")
    if roaming:
        ver_tag = f"Python{sys.version_info.major}{sys.version_info.minor}"
        candidates.extend(
            [
                Path(roaming) / "Python" / ver_tag / "Scripts" / "harbor.exe",
                Path(roaming) / "Python" / ver_tag / "Scripts" / "harbor",
            ]
        )

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)

    raise FileNotFoundError(
        "Harbor CLI ('harbor') not found on PATH or in Python Scripts directories. "
        'Install via `pip install "harbor==0.25.*"` and add its Scripts directory to PATH.'
    )


@dataclass
class FactoryConfig:
    """Global configuration for the Coding Task Factory run."""

    repo_url: str = "https://github.com/pallets/click"
    ref: str = "8.5.1"
    count: int = 5
    out_dir: Path = Path("generated_tasks")
    workspace_dir: Path = Path(".workspace")
    evidence_dir: Path = Path("evidence")
    provider: str = "auto"
    model: str | None = None
    tasks_filter: list[str] = field(default_factory=list)
    skip_mutation: bool = False
    max_repair_retries: int = 3
    max_mutation_rounds: int = 2
    repo_root: Path = Path(".")

    def __post_init__(self) -> None:
        self.repo_root = Path(self.repo_root).resolve()
        if not self.out_dir.is_absolute():
            self.out_dir = (self.repo_root / self.out_dir).resolve()
        if not self.workspace_dir.is_absolute():
            self.workspace_dir = (self.repo_root / self.workspace_dir).resolve()
        if not self.evidence_dir.is_absolute():
            self.evidence_dir = (self.repo_root / self.evidence_dir).resolve()


@dataclass
class LLMCallRecord:
    stage: str
    task_id: str
    provider: str
    model: str
    duration_sec: float
    success: bool
    error: str | None = None


class LLMClient:
    """Multi-provider LLM wrapper supporting env API keys (.env/env) and local CLIs."""

    def __init__(
        self,
        provider: str = "auto",
        model: str | None = None,
        env_path: Path | None = None,
    ) -> None:
        if env_path and env_path.is_file():
            load_dotenv(env_path, override=False)
        else:
            load_dotenv(override=False)

        self.requested_provider = provider or os.getenv("FACTORY_PROVIDER", "auto")
        self.requested_model = model
        self.active_provider: str | None = None
        self.active_model: str | None = None
        self.cli_version: str | None = None
        self.call_records: list[LLMCallRecord] = []
        self._exhausted_providers: set[str] = set()
        self._resolve_initial_provider()

    def _resolve_initial_provider(self) -> None:
        req = self.requested_provider.lower().strip()
        if req != "auto":
            self.active_provider = req
            self.active_model = self.requested_model or self._default_model_for(req)
            if req.endswith("-cli"):
                self.cli_version = self._probe_cli_version(req)
            return

        # Priority 1: API keys in environment / .env
        for prov, env_key in (
            ("anthropic", "ANTHROPIC_API_KEY"),
            ("openai", "OPENAI_API_KEY"),
            ("gemini", "GEMINI_API_KEY"),
        ):
            if os.getenv(env_key, "").strip():
                if self._quick_probe_api(prov):
                    self.active_provider = prov
                    self.active_model = self.requested_model or self._default_model_for(prov)
                    return
                self._exhausted_providers.add(prov)

        # Priority 2: Authenticated local CLIs
        for cli_prov in ("claude-cli", "gemini-cli", "codex-cli"):
            if self._quick_probe_cli(cli_prov):
                self.active_provider = cli_prov
                self.active_model = self.requested_model or cli_prov
                self.cli_version = self._probe_cli_version(cli_prov)
                return

        # Fallback: pick whichever API key is present even if probe failed transiently
        for prov, env_key in (
            ("gemini", "GEMINI_API_KEY"),
            ("anthropic", "ANTHROPIC_API_KEY"),
            ("openai", "OPENAI_API_KEY"),
        ):
            if os.getenv(env_key, "").strip():
                self.active_provider = prov
                self.active_model = self.requested_model or self._default_model_for(prov)
                return

        raise RuntimeError(
            "No working LLM provider found. Set ANTHROPIC_API_KEY, OPENAI_API_KEY, or "
            "GEMINI_API_KEY in environment variables or .env, or authenticate a local CLI."
        )

    def _default_model_for(self, provider: str) -> str:
        env_map = {
            "anthropic": os.getenv("ANTHROPIC_MODEL"),
            "openai": os.getenv("OPENAI_MODEL"),
            "gemini": os.getenv("GEMINI_MODEL"),
        }
        return (env_map.get(provider) or "").strip() or DEFAULT_MODELS.get(provider, provider)

    def _quick_probe_api(self, provider: str) -> bool:
        try:
            if provider == "anthropic":
                key = os.getenv("ANTHROPIC_API_KEY", "").strip()
                r = requests.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                    json={
                        "model": self._default_model_for("anthropic"),
                        "max_tokens": 8,
                        "messages": [{"role": "user", "content": "OK"}],
                    },
                    timeout=12,
                )
                return r.status_code == 200
            if provider == "openai":
                key = os.getenv("OPENAI_API_KEY", "").strip()
                r = requests.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {key}"},
                    json={
                        "model": self._default_model_for("openai"),
                        "messages": [{"role": "user", "content": "OK"}],
                        "max_tokens": 5,
                    },
                    timeout=12,
                )
                return r.status_code == 200
            if provider == "gemini":
                key = os.getenv("GEMINI_API_KEY", "").strip()
                r = requests.get(
                    f"https://generativelanguage.googleapis.com/v1beta/models?key={key}",
                    timeout=12,
                )
                return r.status_code == 200
        except Exception:
            return False
        return False

    def _probe_cli_version(self, cli_prov: str) -> str | None:
        exe_map = {"claude-cli": "claude", "gemini-cli": "gemini", "codex-cli": "codex"}
        exe = shutil.which(exe_map.get(cli_prov, ""))
        if not exe:
            return None
        try:
            res = subprocess.run(
                [exe, "--version"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=10,
            )
            return res.stdout.strip() or None
        except Exception:
            return None

    def _quick_probe_cli(self, cli_prov: str) -> bool:
        exe_map = {"claude-cli": "claude", "gemini-cli": "gemini", "codex-cli": "codex"}
        exe = shutil.which(exe_map.get(cli_prov, ""))
        if not exe:
            return False
        try:
            if cli_prov == "claude-cli":
                res = subprocess.run(
                    [exe, "-p", "Reply OK", "--output-format", "text"],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                return res.returncode == 0 and bool(res.stdout.strip())
            if cli_prov == "gemini-cli":
                res = subprocess.run(
                    [exe, "-p", "Reply OK", "-o", "text"],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                return res.returncode == 0 and bool(res.stdout.strip())
            if cli_prov == "codex-cli":
                res = subprocess.run(
                    [exe, "exec", "--skip-git-repo-check", "-"],
                    input="Reply OK",
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                return res.returncode == 0 and bool(res.stdout.strip())
        except Exception:
            return False
        return False

    def generate_text(
        self,
        prompt: str,
        *,
        system: str = "",
        stage: str = "general",
        task_id: str = "global",
        temperature: float = 0.2,
        max_tokens: int = 16384,
        json_mode: bool = False,
    ) -> str:
        """Call the active LLM provider with automatic retries/model fallback."""
        start = time.monotonic()
        provider = self.active_provider or "gemini"
        model = self.active_model or self._default_model_for(provider)
        last_err: Exception | None = None

        try:
            if provider == "gemini":
                text, used_model = self._call_gemini(
                    prompt,
                    system=system,
                    model=model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                )
                self.active_model = used_model
            elif provider == "anthropic":
                text = self._call_anthropic(
                    prompt, system=system, model=model, temperature=temperature, max_tokens=max_tokens
                )
                used_model = model
            elif provider == "openai":
                text = self._call_openai(
                    prompt, system=system, model=model, temperature=temperature, max_tokens=max_tokens
                )
                used_model = model
            elif provider.endswith("-cli"):
                text = self._call_cli(provider, prompt, system=system)
                used_model = provider
            else:
                raise ValueError(f"Unsupported provider: {provider}")

            self.call_records.append(
                LLMCallRecord(
                    stage=stage,
                    task_id=task_id,
                    provider=provider,
                    model=used_model,
                    duration_sec=round(time.monotonic() - start, 3),
                    success=True,
                )
            )
            return text
        except Exception as exc:
            last_err = exc
            self.call_records.append(
                LLMCallRecord(
                    stage=stage,
                    task_id=task_id,
                    provider=provider,
                    model=model,
                    duration_sec=round(time.monotonic() - start, 3),
                    success=False,
                    error=str(exc)[:400],
                )
            )
            raise RuntimeError(f"LLM call failed ({provider}/{model}): {last_err}") from exc

    def _call_gemini(
        self,
        prompt: str,
        *,
        system: str,
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool = False,
    ) -> tuple[str, str]:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set.")

        candidates = [model] + [m for m in GEMINI_FALLBACK_MODELS if m != model]
        errors: list[str] = []
        for candidate in candidates:
            for attempt in range(2):
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{candidate}:generateContent?key={api_key}"
                )
                gen_cfg: dict[str, Any] = {
                    "temperature": temperature,
                    "maxOutputTokens": max_tokens,
                    "thinkingConfig": {"thinkingBudget": 1024},
                }
                if json_mode:
                    gen_cfg["responseMimeType"] = "application/json"
                payload: dict[str, Any] = {
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": gen_cfg,
                }
                if system:
                    payload["systemInstruction"] = {"parts": [{"text": system}]}
                try:
                    resp = requests.post(url, json=payload, timeout=120)
                    if resp.status_code == 200:
                        data = resp.json()
                        parts = (
                            data.get("candidates", [{}])[0]
                            .get("content", {})
                            .get("parts", [])
                        )
                        text = "".join(
                            p.get("text", "")
                            for p in parts
                            if "text" in p and not p.get("thought")
                        )
                        if text.strip():
                            return text, candidate
                        errors.append(f"{candidate}: empty response")
                        break
                    errors.append(f"{candidate} HTTP {resp.status_code}: {resp.text[:200]}")
                    if resp.status_code in (404, 429, 503):
                        time.sleep(1.5 * (attempt + 1))
                        continue
                    break
                except requests.RequestException as exc:
                    errors.append(f"{candidate}: {exc}")
                    time.sleep(1.5)
        raise RuntimeError("; ".join(errors))

    def _call_anthropic(
        self,
        prompt: str,
        *,
        system: str,
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set.")
        payload: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            payload["system"] = system
        resp = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json=payload,
            timeout=120,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Anthropic HTTP {resp.status_code}: {resp.text[:300]}")
        content = resp.json().get("content", [])
        return "".join(block.get("text", "") for block in content if block.get("type") == "text")

    def _call_openai(
        self,
        prompt: str,
        *,
        system: str,
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set.")
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=120,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"OpenAI HTTP {resp.status_code}: {resp.text[:300]}")
        return resp.json()["choices"][0]["message"]["content"]

    def _call_cli(self, provider: str, prompt: str, *, system: str) -> str:
        full_prompt = f"{system}\n\n{prompt}" if system else prompt
        if provider == "claude-cli":
            exe = shutil.which("claude")
            if not exe:
                raise RuntimeError("claude CLI not found on PATH")
            res = subprocess.run(
                [exe, "-p", full_prompt, "--output-format", "text"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=180,
            )
            if res.returncode != 0:
                raise RuntimeError(res.stderr or res.stdout)
            return res.stdout
        if provider == "gemini-cli":
            exe = shutil.which("gemini")
            if not exe:
                raise RuntimeError("gemini CLI not found on PATH")
            res = subprocess.run(
                [exe, "-p", full_prompt, "-o", "text"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=180,
            )
            if res.returncode != 0:
                raise RuntimeError(res.stderr or res.stdout)
            return res.stdout
        if provider == "codex-cli":
            exe = shutil.which("codex")
            if not exe:
                raise RuntimeError("codex CLI not found on PATH")
            res = subprocess.run(
                [exe, "exec", "--skip-git-repo-check", "-"],
                input=full_prompt,
                capture_output=True,
                text=True,
                timeout=180,
            )
            if res.returncode != 0:
                raise RuntimeError(res.stderr or res.stdout)
            return res.stdout
        raise RuntimeError(f"Unknown CLI provider: {provider}")

    def generate_json(
        self,
        prompt: str,
        *,
        system: str = "",
        stage: str = "general",
        task_id: str = "global",
        temperature: float = 0.15,
        max_tokens: int = 16384,
    ) -> dict[str, Any]:
        """Call generate_text with JSON mode and parse JSON."""
        last_err: Exception | None = None
        for _ in range(2):
            raw = self.generate_text(
                prompt,
                system=system,
                stage=stage,
                task_id=task_id,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=True,
            )
            try:
                return extract_json_object(raw)
            except ValueError as exc:
                last_err = exc
        raise last_err or ValueError("Failed to generate valid JSON")

    def metadata(self) -> dict[str, Any]:
        return {
            "requested_provider": self.requested_provider,
            "active_provider": self.active_provider,
            "active_model": self.active_model,
            "cli_version": self.cli_version,
            "total_calls": len(self.call_records),
            "successful_calls": sum(1 for r in self.call_records if r.success),
            "failed_calls": sum(1 for r in self.call_records if not r.success),
        }


def extract_json_object(text: str) -> dict[str, Any]:
    """Robustly parse a JSON object from raw LLM text or fenced markdown."""
    stripped = text.strip()
    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    fenced = re.findall(r"```(?:json)?\s*\n(.*?)```", stripped, flags=re.DOTALL | re.IGNORECASE)
    for block in fenced:
        try:
            parsed = json.loads(block.strip())
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue

    first = stripped.find("{")
    last = stripped.rfind("}")
    if first != -1 and last > first:
        try:
            parsed = json.loads(stripped[first : last + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    raise ValueError(f"Could not extract valid JSON object from LLM output:\n{stripped[:500]}")
