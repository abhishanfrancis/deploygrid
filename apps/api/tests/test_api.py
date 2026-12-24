"""Boundary tests use a temporary SQLite file and a mocked GitHub REST transport."""

import io
import json
import secrets
import zipfile
from datetime import UTC, datetime

import httpx
import pytest
from fastapi.testclient import TestClient

from grid import cluster
from grid.app import create_app
from grid.config import Settings
from grid.db import Deployment
from grid.github import ACTIVE_STATUS, GitHubError, redact, verify_release

REPO = "example/trusted"
SHA = "a" * 40
PROJECT = {"name": "sample-app", "repository": REPO, "branch": "main"}
SCAN = {"critical": 0, "high": 1, "medium": 2, "low": 3, "passed": True}
ARTIFACT = {
    "sha": SHA, "image": "ghcr.io/" + REPO, "digest": "sha256:" + "b" * 64, "broken": False,
    "environment": "development", "dockerfile": "examples/sample-app/Dockerfile", "scan": SCAN,
}


@pytest.fixture
def server(tmp_path, monkeypatch):
    settings = Settings(
        username="admin", password=secrets.token_urlsafe(), token=secrets.token_urlsafe(),
        database="sqlite:///" + (tmp_path / "test.db").as_posix(), repositories=(REPO,),
        branches=("main",), workflow="deploygrid.yml", secure=False, production=True, interval=5,
        origins=("http://localhost:3000",),
    )
    app = create_app(settings, polling=False)
    worker = app.state.worker
    github = worker.github
    github.client.close()
    calls = []
    workflows = {}
    artifacts = {}

    def api(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        calls.append(path)
        assert request.headers["Authorization"] == "Bearer " + settings.token
        if path == "/user":
            return httpx.Response(200, json={"login": "operator"})
        if path == f"/repos/{REPO}":
            return httpx.Response(200, json={"full_name": REPO, "private": True})
        if path == f"/repos/{REPO}/branches/main":
            return httpx.Response(200, json={"name": "main", "commit": {"sha": SHA, "commit": {"message": "push"}}})
        if path.endswith("/dispatches"):
            inputs = json.loads(request.content)["inputs"]
            number = len(workflows) + 1
            workflows[number] = {
                "id": number, "display_title": "DeployGrid " + inputs["request_id"], "head_sha": SHA,
                "head_branch": "main", "head_repository": {"full_name": REPO}, "run_attempt": 1,
                "path": ".github/workflows/deploygrid.yml", "status": "queued", "event": "workflow_dispatch",
            }
            artifacts[number] = {**ARTIFACT, "scan": SCAN.copy(), "broken": inputs["broken"]}
            return httpx.Response(200, json={"workflow_run_id": number})
        if path.endswith("/jobs"):
            steps = [{"name": stage, "status": "completed", "conclusion": "success"} for stage in ACTIVE_STATUS]
            return httpx.Response(200, json={"jobs": [{"steps": steps}]})
        if path.endswith("/artifacts"):
            number = int(path.split("/")[-2])
            name = "scan" if workflows[number].get("conclusion") == "failure" else "release"
            return httpx.Response(200, json={"artifacts": [{"id": number, "name": name, "expired": False}]})
        if path.endswith("/cancel"):
            return httpx.Response(202, json={})
        if path.endswith("/runs"):
            return httpx.Response(200, json={"workflow_runs": list(workflows.values())})
        if "/actions/runs/" in path:
            return httpx.Response(200, json=workflows[int(path.split("/")[-1])])
        return httpx.Response(404, json={})

    def archive(path, limit):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            if path.endswith("/logs"):
                zf.writestr("0_Test.txt", "Testing " + settings.token)
            else:
                number = int(path.split("/")[-2])
                if workflows[number]["conclusion"] == "failure":
                    zf.writestr("scan.json", json.dumps(artifacts[number]["scan"]))
                else:
                    zf.writestr("release.json", json.dumps(artifacts[number]))
        return buf.getvalue()

    github.client = httpx.Client(base_url="https://api.github.com", transport=httpx.MockTransport(api),
                                 headers={"Authorization": "Bearer " + settings.token})
    monkeypatch.setattr(github, "archive", archive)
    monkeypatch.setattr(cluster, "logs", lambda project: "api_key=" + settings.password)
    with TestClient(app, base_url="http://localhost:3000/api/v1/") as client:
        yield client, settings, worker, calls, workflows, artifacts


@pytest.fixture
def logged_in(server):
    client, settings, *_ = server
    result = client.post("auth/login", json={"username": settings.username, "password": settings.password})
    assert result.status_code == 200, result.text
    assert "HttpOnly" in result.headers["set-cookie"] and "SameSite=strict" in result.headers["set-cookie"]
    return client


def test_session_auth_and_redaction(server):
    client, settings, worker, calls, *_ = server
    assert client.get("health").json() == {"status": "ok"}
    assert client.get("projects").status_code == 401
    assert client.post("projects", json=PROJECT).status_code == 401
    creds = {"username": settings.username, "password": settings.password}
    assert client.post("auth/login", json={**creds, "password": ""}).status_code == 401
    assert client.post("auth/login", json=creds, headers={"origin": "https://example.com"}).status_code == 403
    assert client.post("auth/login", json=creds).status_code == 200
    assert client.get("auth/me").json() == {"username": "admin"}
    output = client.get("settings")
    assert output.json()["connected"]
    assert settings.password not in output.text and settings.token not in output.text
    session = client.cookies.get("deploygrid_session")
    assert client.post("auth/logout", json={}).status_code == 200
    assert client.get("auth/me", headers={"Cookie": f"deploygrid_session={session}"}).status_code == 401
    assert calls == ["/user"]


@pytest.mark.parametrize("invalid,code", [
    ({"repository": "stranger/untrusted"}, 403), ({"branch": "fork"}, 403), ({"dockerfile": "../Dockerfile"}, 422),
    ({"port": 65536}, 422), ({"health_path": "/../secret"}, 422), ({"name": "<script>"}, 422),
    ({"environment": "production", "auto_deploy": True}, 422), ({"target": "other"}, 422),
])
def test_invalid_before_any_github_request(server, logged_in, invalid, code):
    assert logged_in.post("projects", json={**PROJECT, **invalid}).status_code == code
    assert not server[3]


def test_projects_and_repository_access(server, logged_in):
    client = logged_in
    assert client.get("repositories").json() == [{"full_name": REPO, "private": True}]
    assert client.get(f"repositories/{REPO}/branches").json() == [{"name": "main", "sha": SHA, "message": "push"}]
    assert client.get("repositories/evil/project/branches").status_code == 403
    response = client.post("projects", json=PROJECT)
    assert response.status_code == 201, response.text
    key = response.json()["id"]
    assert client.post("projects", json=PROJECT).status_code == 409
    assert client.patch(f"projects/{key}", json={"name": "renamed"}).json()["name"] == "renamed"
    assert client.patch(f"projects/{key}", json={"port": -1}).status_code == 422
    assert client.get(f"projects/{key}").json()["port"] == 8000
    assert client.delete(f"projects/{key}").status_code == 204
    assert client.get(f"projects/{key}").status_code == 404


def test_deploy_restore_and_cancel(server, logged_in, monkeypatch):
    client, settings, worker, calls, workflows, artifacts = server
    key = client.post("projects", json=PROJECT).json()["id"]
    deployed = []

    def rollout(project, release, previous, log):
        deployed.append(release["digest"])
        log("Verifying readiness")
        if release["broken"]:
            assert previous and previous["digest"] == ARTIFACT["digest"]
            log("Rolling back to " + previous["digest"])
            return {"status": "ROLLED_BACK", "url": "http://127.0.0.1:12345", "error": "readiness failed"}
        return {"status": "SUCCESS", "url": "http://127.0.0.1:12345", "error": None}

    monkeypatch.setattr(cluster, "deploy", rollout)
    first = client.post(f"projects/{key}/deploy", json={}).json()
    assert first["status"] == "QUEUED"
    assert client.post(f"projects/{key}/deploy", json={}).status_code == 409
    assert client.delete(f"projects/{key}").status_code == 409
    worker.poll()
    assert client.get("deployments").json()[0]["status"] == "QUEUED"
    workflows[1].update(status="completed", conclusion="success")
    worker.poll()
    verified = client.get("deployments").json()[0]
    assert verified["status"] == "SUCCESS" and verified["digest"] == ARTIFACT["digest"]
    assert verified["scan"] == SCAN and verified["completed_at"] and verified["duration_seconds"] >= 0
    output = client.get(f"deployments/{first['id']}/logs")
    assert settings.password not in output.text and settings.token not in output.text
    assert "Testing ***" in output.json()["logs"]
    assert client.patch(f"projects/{key}", json={"environment": "production"}).status_code == 409
    drill = client.post(f"projects/{key}/deploy", json={"broken": True}).json()
    workflows[2].update(status="completed", conclusion="success")
    artifacts[2]["digest"] = "sha256:" + "0" * 64
    worker.poll()
    failure = client.get(f"deployments/{drill['id']}").json()
    assert failure["status"] == "ROLLED_BACK" and failure["rollback_id"] == verified["id"]
    assert client.post(f"deployments/{drill['id']}/rollback", json={}).status_code == 409
    restoration = client.post(f"deployments/{first['id']}/rollback", json={}).json()
    assert restoration["rollback_id"] == first["id"]
    worker.poll()
    assert deployed == [ARTIFACT["digest"], artifacts[2]["digest"], ARTIFACT["digest"]]
    assert client.get(f"projects/{key}").json()["latest_status"] == "SUCCESS"
    pending = client.post(f"projects/{key}/deploy", json={}).json()
    assert client.post(f"deployments/{pending['id']}/cancel", json={}).json()["status"] == "CANCELLED"
    assert calls[-1].endswith("/3/cancel")
    assert len(client.get("deployments", params={"project_id": key}).json()) == 4
    assert client.delete(f"projects/{key}").status_code == 204
    assert client.get("deployments").json() == []


@pytest.mark.parametrize("modification", [
    {"sha": "c" * 40}, {"image": "ghcr.io/attacker/image"}, {"scan": {**SCAN, "critical": 1}},
    {"scan": {**SCAN, "passed": False}}, {"digest": "latest"}, {"broken": True}, {"environment": "production"},
])
def test_fail_closed_artifact(modification):
    deployment = Deployment(sha=SHA, snapshot={**PROJECT, "dockerfile": ARTIFACT["dockerfile"], "port": 8000,
                                               "health_path": "/health",
                                               "environment": "development"}, broken=False)
    with pytest.raises(GitHubError):
        verify_release({**ARTIFACT, **modification}, deployment)


def test_wrong_run_rejected_before_download(server, logged_in):
    client, _, worker, calls, workflows, artifacts = server
    key = client.post("projects", json=PROJECT).json()["id"]
    client.post(f"projects/{key}/deploy", json={})
    workflows[1]["head_sha"] = "f" * 40
    worker.poll()
    assert client.get("deployments").json()[0]["status"] == "FAILED"
    assert all("artifacts" not in path for path in calls)


def test_production_requires_confirmation_and_cannot_break(server, logged_in):
    key = logged_in.post("projects", json={**PROJECT, "environment": "production"}).json()["id"]
    assert logged_in.post(f"projects/{key}/deploy", json={}).status_code == 403
    assert logged_in.post(f"projects/{key}/deploy", json={"confirm_production": True, "broken": True}).status_code == 403
    assert logged_in.post(f"projects/{key}/deploy", json={"confirm_production": True}).status_code == 202


def test_blocked_image_never_reaches_cluster(server, logged_in, monkeypatch):
    client, _, worker, calls, workflows, artifacts = server
    key = client.post("projects", json=PROJECT).json()["id"]
    client.post(f"projects/{key}/deploy", json={})
    workflows[1].update(status="completed", conclusion="failure")
    artifacts[1]["scan"].update(critical=1, passed=False)
    monkeypatch.setattr(cluster, "deploy", lambda *args: pytest.fail("Rejected image reached Kind."))
    worker.poll()
    result = client.get("deployments").json()[0]
    assert result["scan"] == artifacts[1]["scan"]
    assert result["status"] == "FAILED" and result["image"] is None


def test_local_restore_uses_digest_without_github(server, logged_in, monkeypatch):
    monkeypatch.delenv("DEPLOYGRID_LOCAL_SAMPLE", raising=False)
    client, settings, worker, calls, *_ = server
    from grid.db import Project
    from grid.schema import ProjectInput

    with worker.sessions.begin() as db:
        source = ProjectInput(**{**PROJECT, "repository": "local/sample-app"})
        project = Project(name=source.name, config=source.model_dump(exclude={"name"}))
        db.add(project)
        db.flush()
        release = {**ARTIFACT, "image": "kind-registry:5000/deploygrid/sample-app", "port": 8000, "health_path": "/health"}
        row = Deployment(project_id=project.id, snapshot=project.snapshot(), sha=SHA, message="sample", release=release)
        db.add(row)
        db.flush()
        row.finish("SUCCESS")

    def restore(snapshot, selected, previous, log):
        assert selected["digest"] == release["digest"]
        return {"status": "SUCCESS", "url": None, "error": None}

    monkeypatch.setattr(cluster, "deploy", restore)
    assert client.post(f"projects/{row.project_id}/deploy", json={}).status_code == 403
    retry = client.post(f"deployments/{row.id}/rollback", json={})
    assert retry.status_code == 202, retry.text
    worker.poll()
    result = client.get("deployments").json()[0]
    assert result["status"] == "SUCCESS" and result["rollback_id"] == row.id
    assert not calls


def test_auto_deploy_only_latest_push_once(server, logged_in, monkeypatch):
    client, settings, worker, calls, workflows, artifacts = server
    project = client.post("projects", json={**PROJECT, "auto_deploy": True}).json()
    workflows[11] = {
        "id": 11, "display_title": "DeployGrid " + SHA, "head_sha": SHA,
        "head_branch": "main", "head_repository": {"full_name": REPO}, "run_attempt": 1,
        "path": ".github/workflows/deploygrid.yml", "status": "completed", "event": "push",
        "created_at": datetime.now(UTC).isoformat(), "conclusion": "failure",
    }
    for _ in range(3):
        worker.poll()
    rows = client.get("deployments").json()
    assert len(rows) == 1 and rows[0]["project_id"] == project["id"] and rows[0]["status"] == "FAILED"


def test_duration_fixed_after_finish():
    row = Deployment(id="test", project_id="test", snapshot={**PROJECT, "environment": "staging", "target": "kind"},
                     message="Test", sha=SHA, started=100, completed=114.123, status="FAILED", stages={})
    assert row.view().duration_seconds == 14.12


def test_masking(server):
    _, settings, *_ = server
    message = f"password=secret\nBearer aaa.bbb.ccc\n{settings.password}\nhttps://user:pwd@repo.com/one\nghp_abcdefg"
    result = redact(message, settings)
    for value in (settings.password, "secret", "aaa", "pwd", "ghp_"):
        assert value not in result


def test_activity_metadata_survives_project_removal(server, logged_in):
    client = logged_in
    project = client.post("projects", json=PROJECT).json()
    assert client.delete("projects/" + project["id"]).status_code == 204
    events = client.get("audit").json()
    assert events[0]["resource_id"] == project["id"]
    assert events[0]["action"].endswith("/projects/{key}")
    assert events[0]["actor"] == "admin"
    assert server[1].password not in json.dumps(events)
    assert server[1].token not in json.dumps(events)


def test_monitor_refreshes_after_rollout(server, logged_in, monkeypatch):
    client, _, worker, *_ = server
    project = client.post("projects", json=PROJECT).json()
    calls = []

    def monitor(data):
        calls.append(data["id"])
        return {"project_id": data["id"], "health": "healthy", "url": f"http://127.0.0.1:{18000 + len(calls)}"}

    monkeypatch.setattr(cluster, "monitor", monitor)
    old = client.get("monitoring").json()
    assert client.get("monitoring").json() == old
    deployment = client.post("projects/" + project["id"] + "/deploy", json={}).json()
    with worker.sessions.begin() as db:
        db.get(Deployment, deployment["id"]).finish("SUCCESS")
    assert client.get("monitoring").json() != old
    assert len(calls) == 2


def test_local_dispatch_requires_clean_explicit_sample(server, logged_in, monkeypatch):
    from grid.db import Project
    from grid.schema import ProjectInput
    from scripts import local_release

    client, _, worker, calls, *_ = server
    source = ProjectInput(**{**PROJECT, "repository": "local/sample-app"})
    with worker.sessions.begin() as db:
        project = Project(name=source.name, config=source.model_dump(exclude={"name"}))
        db.add(project)
        db.flush()
    route = f"projects/{project.id}/deploy"
    monkeypatch.setenv("DEPLOYGRID_LOCAL_SAMPLE", "true")
    monkeypatch.setattr(local_release, "revision", lambda: (SHA, "main"))
    monkeypatch.setattr(local_release, "command", lambda *args: "Local delivery test")
    assert client.post(route, json={"broken": True}).status_code == 409
    response = client.post(route, json={})
    assert response.status_code == 202
    assert client.post(route, json={}).status_code == 409
    assert client.post("deployments/" + response.json()["id"] + "/cancel").status_code == 202
    assert not calls


def test_migrations_refuse_future_database(tmp_path):
    from grid.db import initialize
    from sqlalchemy import create_engine
    engine = create_engine("sqlite:///" + (tmp_path / "future.db").as_posix())
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA user_version=3")
    with pytest.raises(RuntimeError):
        initialize(engine)
    engine.dispose()
