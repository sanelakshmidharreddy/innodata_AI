"""Contract tests for the Track 1 Web Command Center API."""

from __future__ import annotations

import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from web.backend.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


def test_health_payload(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["overall"] in {"ok", "degraded", "error"}
    assert {"docker", "harbor", "llm", "repo", "target", "workspace"} <= body.keys()
    assert body["docker"]["status"] in {"ok", "error"}
    # Secrets must never leak through the health probe.
    serialized = response.text.lower()
    for marker in ("api_key", "aiza", "sk-ant-", "bearer "):
        assert marker not in serialized


def test_overview_matches_workspace(client: TestClient) -> None:
    response = client.get("/api/overview")
    assert response.status_code == 200
    body = response.json()
    assert body["kpis"]["tasks"]["total"] == len(body["scorecard"])
    assert body["kpis"]["lint"]["passed"] == body["kpis"]["lint"]["total"]
    assert body["kpis"]["nop"]["passed"] == body["kpis"]["nop"]["total"]
    assert body["kpis"]["oracle"]["passed"] == body["kpis"]["oracle"]["total"]
    for row in body["scorecard"]:
        assert len(row["base_commit"]) == 40
        assert row["nop"] == 0.0
        assert row["oracle"] == 1.0
        assert row["mutation_killed"] == row["mutation_total"]


def test_task_list_and_detail(client: TestClient) -> None:
    listing = client.get("/api/tasks")
    assert listing.status_code == 200
    tasks = listing.json()["tasks"]
    assert tasks, "generated_tasks/ must expose at least one package"
    first = tasks[0]
    detail = client.get(f"/api/tasks/{first['task_id']}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["task_id"] == first["task_id"]
    assert "instruction.md" in body["files"]
    assert "solution/fix.patch" in body["files"]
    assert body["toml"]["parsed"]["schema_version"] == "1.4"
    assert body["line_endings"]["solution/solve.sh"]["lf_only"] is True
    assert body["diff_lines"], "fix.patch must parse into renderable rows"


def test_task_download_is_valid_zip(client: TestClient) -> None:
    task_id = client.get("/api/tasks").json()["tasks"][0]["task_id"]
    response = client.get(f"/api/tasks/{task_id}/download")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    names = archive.namelist()
    assert f"{task_id}/task.toml" in names
    assert any(name.endswith("instruction.md") for name in names)


def test_evidence_endpoints(client: TestClient) -> None:
    telemetry = client.get("/api/evidence/telemetry")
    assert telemetry.status_code == 200
    assert len(telemetry.json()["tasks"]) >= 5

    mutations = client.get("/api/evidence/mutations")
    assert mutations.status_code == 200
    assert mutations.json()["tasks"][0]["total_mutants"] > 0

    diversity = client.get("/api/evidence/diversity")
    assert diversity.status_code == 200
    assert diversity.json()["total_tasks"] >= 5

    logs = client.get("/api/evidence/logs", params={"limit": 10})
    assert logs.status_code == 200
    assert logs.json()["count"] <= 10
    if logs.json()["files"]:
        rel = logs.json()["files"][0]["path"]
        content = client.get(f"/api/evidence/logs/{rel}")
        assert content.status_code == 200
        assert content.json()["path"] == rel


def test_adapters_and_dataset(client: TestClient) -> None:
    response = client.get("/api/adapters")
    assert response.status_code == 200
    body = response.json()
    assert {entry["repo_slug"] for entry in body["adapters"]} == {
        "pallets/click",
        "colinhacks/zod",
        "open-source-parsers/jsoncpp",
    }
    assert body["dataset"]["raw"].strip()
    assert len(body["blueprints"]) == 5


@pytest.mark.parametrize(
    "url",
    [
        "/api/tasks/..%2F..%2Fetc",
        "/api/tasks/..",
        "/api/evidence/logs/%2e%2e%2f%2e%2e%2f.env",
        "/api/evidence/logs/..%5C..%5C.env",
    ],
)
def test_path_traversal_is_rejected(client: TestClient, url: str) -> None:
    response = client.get(url)
    assert response.status_code in {400, 404, 405}
    assert response.status_code != 200


def test_unknown_task_and_job(client: TestClient) -> None:
    assert client.get("/api/tasks/not_a_real_task").status_code == 404
    assert client.get("/api/jobs/job_deadbeef0000").status_code == 404
    assert client.post("/api/jobs/job_deadbeef0000/cancel").status_code == 404
