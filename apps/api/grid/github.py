"""GitHub REST boundary. Only trusted repositories, approved branches and fixed API routes."""

import base64
import io
import json
import re
import zipfile
from datetime import UTC, datetime
from urllib.parse import quote, urlparse

import httpx
from pydantic import ValidationError

from .config import Settings
from .db import Deployment
from .schema import Release

STEP_STATES = {
    "success": "SUCCESS",
    "failure": "FAILED",
    "timed_out": "FAILED",
    "skipped": "SKIPPED",
    "cancelled": "CANCELLED",
    "in_progress": "RUNNING",
    "queued": "PENDING",
}
ACTIVE_STATUS = {
    "Test": "TESTING",
    "Build": "BUILDING",
    "Source scan": "SCANNING",
    "Scan": "SCANNING",
    "Publish": "PUBLISHING",
}


class GitHubError(Exception):
    def __init__(self, message: str, status: int = 502):
        self.status = status
        super().__init__(message)


class IdentityError(GitHubError):
    """An observed workflow can never be authorized for the pending request."""


def verify_run(run: dict, deployment: Deployment, workflow: str) -> None:
    project = deployment.snapshot
    event = "push" if deployment.id.startswith("push-") else "workflow_dispatch"
    title = "DeployGrid " + (deployment.sha if event == "push" else deployment.id)
    if not (
        run["id"] == deployment.run_id
        and run["head_branch"] == project["branch"]
        and run["head_sha"] == deployment.sha
        and run["head_repository"]["full_name"].lower() == project["repository"]
        and run["event"] == event
        and run["display_title"] == title
        and run["path"] == ".github/workflows/" + workflow
        and run["run_attempt"] == 1
    ):
        raise IdentityError("Workflow identity mismatch. Verify the repository, branch, commit and workflow.")


def verify_release(data: dict, deployment: Deployment) -> dict:
    project = deployment.snapshot
    try:
        release = Release.model_validate(data)
    except ValidationError:
        raise GitHubError("Invalid release metadata.") from None
    expected = "ghcr.io/" + project["repository"]
    if project["repository"] == "local/sample-app" and deployment.run_id is None:
        expected = "kind-registry:5000/deploygrid/sample-app"
    if (release.sha != deployment.sha or release.image != expected
            or release.dockerfile != project["dockerfile"] or release.broken != deployment.broken
            or release.environment != project["environment"]):
        raise GitHubError("Release differs from requested source, image, environment or build settings.")
    if not release.scan.passed or release.scan.critical != 0:
        raise GitHubError("Image blocked by scan policy.")
    return {**release.model_dump(), "port": project["port"], "health_path": project["health_path"]}


def redact(text: str, settings: Settings) -> str:
    """Additional masking after Actions' masking. Treat third-party output as sensitive."""
    for secret in [settings.password, settings.token]:
        if secret:
            for value in (secret, quote(secret, safe=""), base64.b64encode(secret.encode()).decode()):
                text = text.replace(value, "***")
    text = re.sub(r"(?i)\b(?:gh[pousr]_|github_pat_)[\w-]+", "***", text)
    text = re.sub(r"(?i)://[^\s/]+@", "://***@", text)
    text = re.sub(r"(?i)(?:bearer |basic )[\w.+/=-]+", "***", text)
    text = re.sub(r'''(?i)([\w-]*(?:password|passwd|secret|token|api[_-]?key|authorization|cookie|credential|signature|sig)["']?[\s:=]+)[^\r\n]*''', r"\1***", text)
    return re.sub(r"-----BEGIN [^-]*PRIVATE KEY-----[\s\S]*?(?:-----END [^-]*PRIVATE KEY-----|$)", "***", text)


class GitHub:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = httpx.Client(
            base_url="https://api.github.com",
            headers={"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2026-03-10",
                     "Authorization": "Bearer " + settings.token},
            timeout=12, follow_redirects=False,
        )

    def trust(self, repository: str, branch: str | None = None) -> None:
        if repository.lower() == "local/sample-app" or repository.lower() not in self.settings.repositories:
            raise GitHubError("Repository is outside DEPLOYGRID_REPOS.", 403)
        if branch is not None and branch not in self.settings.branches:
            raise GitHubError("Branch is outside DEPLOYGRID_BRANCHES.", 403)

    def request(self, path: str, *, body: dict | None = None, params: dict | None = None,
                redirect: bool = False) -> dict:
        if not self.settings.token:
            raise GitHubError("Configure DEPLOYGRID_GITHUB_TOKEN on the server.", 503)
        try:
            response = self.client.request("POST" if body is not None else "GET", path, params=params, json=body)
            if redirect and response.status_code == 302:
                return {"location": response.headers["location"]}
            if response.status_code in (401, 403, 404, 422):
                raise GitHubError({
                    401: "GitHub rejected the server token.",
                    403: "GitHub denied access or the API limit was reached.",
                    404: "GitHub resource unavailable. Check repository, branch, workflow and token access.",
                    422: "GitHub rejected the configured workflow inputs or ref.",
                }[response.status_code], response.status_code if response.status_code in (404, 422) else 502)
            response.raise_for_status()
            return response.json() if response.content else {}
        except (httpx.HTTPError, ValueError, KeyError):
            raise GitHubError("Could not complete GitHub API request.") from None

    def repository(self, name: str) -> dict:
        self.trust(name)
        repo = self.request(f"/repos/{name}")
        if repo["full_name"].lower() != name.lower():
            raise GitHubError("Repository identity changed.")
        return {"full_name": repo["full_name"], "private": repo["private"]}

    def branch(self, repo: str, branch: str) -> dict:
        self.trust(repo, branch)
        result = self.request(f"/repos/{repo}/branches/{quote(branch, safe='')}")
        if result["name"] != branch:
            raise GitHubError("Branch identity changed.")
        head = result["commit"]
        return {"name": branch, "sha": head["sha"], "message": redact(head["commit"]["message"][:512], self.settings)}

    def dispatch(self, deployment: Deployment) -> int:
        project = deployment.snapshot
        repo, branch = project["repository"], project["branch"]
        self.trust(repo, branch)
        response = self.request(f"/repos/{repo}/actions/workflows/{self.settings.workflow}/dispatches", body={
            "ref": branch,
            "inputs": {"request_id": deployment.id, "dockerfile": project["dockerfile"],
                       "broken": deployment.broken, "environment": project["environment"]},
        })
        if type(response.get("workflow_run_id")) is not int:
            raise GitHubError("GitHub omitted workflow run ID. Check Actions before retrying.")
        return response["workflow_run_id"]

    def pushes(self, repo: str, branch: str, since: float) -> list[dict]:
        self.trust(repo, branch)
        params = {"event": "push", "branch": branch, "per_page": 30,
                  "created": ">=" + datetime.fromtimestamp(since, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
        path = f"/repos/{repo}/actions/workflows/{self.settings.workflow}/runs"
        return self.request(path, params=params)["workflow_runs"]

    def run(self, deployment: Deployment) -> dict:
        repo = deployment.snapshot["repository"]
        path = f"/repos/{repo}/actions/runs/{deployment.run_id}"
        run = self.request(path)
        verify_run(run, deployment, self.settings.workflow)
        return run

    def steps(self, deployment: Deployment) -> dict[str, str]:
        repo = deployment.snapshot["repository"]
        data = self.request(f"/repos/{repo}/actions/runs/{deployment.run_id}/jobs")
        return {step["name"]: STEP_STATES.get(step["conclusion"] or step["status"], "PENDING")
                for job in data["jobs"] for step in job["steps"] if step["name"] in ACTIVE_STATUS}

    def archive(self, path: str, limit: int) -> bytes:
        url = self.request(path, redirect=True).get("location", "")
        if urlparse(url).scheme != "https":
            raise GitHubError("Invalid GitHub download redirect.")
        # Never forward the bearer token to signed object storage.
        try:
            with httpx.stream("GET", url, timeout=15) as response:
                response.raise_for_status()
                result = bytearray()
                for chunk in response.iter_bytes():
                    if len(result) + len(chunk) > limit:
                        raise GitHubError("GitHub archive exceeds local size limit.")
                    result.extend(chunk)
                return bytes(result)
        except httpx.HTTPError:
            raise GitHubError("GitHub archive unavailable.") from None

    def artifact(self, deployment: Deployment, *, failed: bool = False) -> dict:
        repo = deployment.snapshot["repository"]
        items = self.request(f"/repos/{repo}/actions/runs/{deployment.run_id}/artifacts")["artifacts"]
        name = "scan" if failed else "release"
        filename = name + ".json"
        releases = [item for item in items if item["name"] == name and not item["expired"]]
        if len(releases) != 1:
            raise GitHubError(f"One unexpired {name} artifact is required.")
        data = self.archive(f"/repos/{repo}/actions/artifacts/{releases[0]['id']}/zip", 256000)
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if archive.getinfo(filename).file_size > 64000:
                    raise GitHubError("Oversized release metadata.")
                value = json.loads(archive.read(filename))
                if not isinstance(value, dict):
                    raise ValueError
                return {"scan": value} if failed else value
        except (KeyError, ValueError, zipfile.BadZipFile):
            raise GitHubError("Malformed GitHub release artifact.") from None

    def logs(self, deployment: Deployment) -> str:
        repo = deployment.snapshot["repository"]
        data = self.archive(f"/repos/{repo}/actions/runs/{deployment.run_id}/logs", 5_000_000)
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                # GitHub includes both a job summary file and per-step files.
                jobs = [item for item in archive.infolist() if "/" not in item.filename and item.filename.endswith(".txt")]
                if sum(item.file_size for item in jobs) > 8_000_000:
                    raise GitHubError("Open the Actions run for large log files.")
                return redact("\n".join(archive.read(item).decode(errors="replace") for item in jobs), self.settings)[-150000:]
        except zipfile.BadZipFile:
            raise GitHubError("Could not read GitHub logs.") from None
