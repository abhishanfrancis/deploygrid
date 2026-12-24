"""One serial consumer per workspace. GitHub hosts connected repository builds.

The write lock serializes short queue transitions with API mutations. No database
transaction spans the comparatively long Kubernetes rollout or its compensation.
"""

import logging
from datetime import datetime
from threading import Event, RLock
from time import time

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from . import cluster
from .db import FINISHED, LOCAL, Deployment, Project
from .github import ACTIVE_STATUS, GitHub, GitHubError, IdentityError, redact, verify_release
from .schema import Scan

logger = logging.getLogger("deploygrid.worker")


class Worker:
    def __init__(self, sessions: sessionmaker, github: GitHub):
        self.sessions = sessions
        self.github = github
        self.settings = github.settings
        self.lock = RLock()
        self.stop = Event()
        self.wake = Event()
        self.sync_errors: dict[str, str] = {}

    def recover(self) -> None:
        """Polling is resumable. Never silently repeat an interrupted cluster mutation."""
        with self.sessions.begin() as db:
            for row in db.scalars(select(Deployment).where(Deployment.status.in_(LOCAL))):
                row.finish("FAILED", "Worker stopped during rollout. Check cluster health and restore a verified version.")
            for row in db.scalars(select(Deployment).where(Deployment.run_id.is_(None),
                                                           Deployment.status.not_in(FINISHED))):
                row.finish("FAILED", "Lost workflow correlation. Check GitHub Actions before retrying.")

    def run(self) -> None:
        while not self.stop.is_set():
            self.wake.clear()
            try:
                self.poll()
            except Exception as exc:
                # Keep credentials, remote payloads and SQL parameters out of server logs.
                logger.error("Polling interrupted (%s). Retrying.", type(exc).__name__)
            self.wake.wait(self.settings.interval)

    def poll(self) -> None:
        with self.sessions() as db:
            projects = list(db.scalars(select(Project.id)))
        for key in projects:
            if self.stop.is_set():
                return
            try:
                with self.sessions() as db:
                    project = db.get(Project, key)
                    if not project:
                        continue
                    active = db.scalar(project.history().where(Deployment.status.not_in(FINISHED | LOCAL)))
                    if active:
                        self.advance(active)
                    elif project.config["auto_deploy"] and not project.active(db):
                        self.ingest(project)
                self.sync_errors.pop(key, None)
            except Exception as exc:
                reason = str(exc) if isinstance(exc, GitHubError) else f"Polling failed ({type(exc).__name__})."
                self.sync_errors[key] = reason
                with self.lock, self.sessions.begin() as db:
                    project = db.get(Project, key)
                    if not project:
                        continue
                    row = db.scalar(project.history().where(Deployment.status.not_in(FINISHED)))
                    if row and (row.status in LOCAL or time() - row.started > 3600):
                        row.finish("FAILED", reason)
                    elif row and row.error != reason:
                        row.error = reason
                        row.record("Retrying: " + reason)

    def ingest(self, project: Project) -> None:
        """Only adopt the latest push from this project's watch window. Skip stale heads."""
        config = project.config
        repo, branch = config["repository"], config["branch"]
        if config["environment"] == "production":
            return
        runs = self.github.pushes(repo, branch, project.auto_since)
        candidates = [run for run in runs if run["id"] > project.push_cursor
                      and datetime.fromisoformat(run["created_at"]).timestamp() >= project.auto_since
                      and run["event"] == "push" and run["head_branch"] == branch and run.get("conclusion") != "skipped"
                      and run["display_title"] == "DeployGrid " + run["head_sha"]]
        if not candidates:
            return
        run = max(candidates, key=lambda item: item["id"])
        head = self.github.branch(repo, branch)
        with self.lock, self.sessions.begin() as db:
            current = db.get(Project, project.id)
            if (not current or current.auto_since != project.auto_since or current.active(db)
                    or run["id"] <= current.push_cursor):
                return
            current.push_cursor = run["id"]
            if head["sha"] != run["head_sha"]:
                return
            row = Deployment(id=f"push-{project.id}-{run['id']}", project_id=project.id,
                             snapshot=current.snapshot(), run_id=run["id"], sha=head["sha"],
                             message=head["message"], started=datetime.fromisoformat(run["created_at"]).timestamp())
            db.add(row)
            db.flush()
            row.record("Observed automatic push workflow.")

    def advance(self, row: Deployment) -> None:
        project = row.snapshot
        if project["repository"] == "local/sample-app" and not row.rollback_id:
            from scripts.local_release import pipeline

            with self.lock, self.sessions.begin() as db:
                current = db.get(Deployment, row.id)
                if not current or current.status != "QUEUED":
                    return
                current.status = "DEPLOYING"
            pipeline(self.sessions, row.id)
            self.rollout(row.id)
            return
        if project["repository"] != "local/sample-app":
            self.github.trust(project["repository"], project["branch"])
        if row.rollback_id:
            verify_release(row.release, row)
            self.rollout(row.id)
            return
        if time() - row.started > 3600:
            self.fail(row.id, "Timed out waiting for Actions. Check GitHub before retrying.")
            return
        try:
            run = self.github.run(row)
        except IdentityError as exc:
            self.fail(row.id, str(exc))
            return
        steps = self.github.steps(row)
        done = run["status"] == "completed"
        with self.lock, self.sessions.begin() as db:
            current = db.get(Deployment, row.id)
            if not current or current.status in FINISHED:
                return
            current.error = None
            current.stages.update(steps)
            if not done:
                state = "QUEUED" if run["status"] in ("queued", "waiting", "requested", "pending") else "RUNNING"
                current.status = next((ACTIVE_STATUS[name] for name, value in steps.items() if value == "RUNNING"), state)
                return
            if run["conclusion"] == "cancelled":
                current.finish("CANCELLED")
                return

        data = {}
        try:
            data = self.github.artifact(row, failed=run["conclusion"] != "success")
            scan = Scan.model_validate(data["scan"])
        except (GitHubError, KeyError, ValidationError):
            scan = None
        with self.lock, self.sessions.begin() as db:
            current = db.get(Deployment, row.id)
            if not current or current.status in FINISHED:
                return
            current.scan = scan.model_dump() if scan else None
            if run["conclusion"] != "success":
                current.finish("FAILED", f"Actions concluded with {run['conclusion']}. See workflow logs.")
                return
            if not all(steps.get(step) == "SUCCESS" for step in ACTIVE_STATUS):
                current.finish("FAILED", "Required Actions steps did not all succeed.")
                return
            try:
                current.release = verify_release(data, current)
            except GitHubError as exc:
                current.finish("FAILED", str(exc))
                return
            current.record("Verified Actions run, vulnerability policy and immutable release metadata.")
        self.rollout(row.id)

    def fail(self, key: str, reason: str) -> None:
        with self.lock, self.sessions.begin() as db:
            row = db.get(Deployment, key)
            if row and row.status not in FINISHED:
                row.finish("FAILED", reason)

    def rollout(self, key: str) -> None:
        with self.lock, self.sessions.begin() as db:
            row = db.get(Deployment, key)
            if not row or row.status in FINISHED:
                return
            if row.snapshot["repository"] != "local/sample-app":
                self.github.trust(row.snapshot["repository"], row.snapshot["branch"])
            elif row.release["image"] != "kind-registry:5000/deploygrid/sample-app":
                raise GitHubError("Local sample image does not match the trusted local registry.")
            history = select(Deployment).where(Deployment.project_id == row.project_id,
                                                 Deployment.status == "SUCCESS").order_by(Deployment.started.desc())
            prior = db.scalar(history)
            previous = prior.release if prior else None
            if prior and prior.snapshot["repository"] != "local/sample-app":
                try:
                    self.github.trust(prior.snapshot["repository"], prior.snapshot["branch"])
                except GitHubError:
                    previous = None
                    row.record("Previous release is outside the current trust policy. Automatic restoration unavailable.")
            row.status = "DEPLOYING"
            row.stages["Deploy"] = "RUNNING"
            project, release = row.snapshot, row.release
            row.record("Deploying " + release["image"] + "@" + release["digest"])

        def log(message: str) -> None:
            with self.lock, self.sessions.begin() as db:
                current = db.get(Deployment, key)
                current.record(redact(message, self.settings))
                if message.startswith("Verifying ") and current.status != "ROLLING_BACK":
                    current.stages["Deploy"] = "SUCCESS"
                    current.stages["Verify"] = "RUNNING"
                    current.status = "VERIFYING"
                elif message.startswith("Rolling back "):
                    current.status = "ROLLING_BACK"
                    current.stages["Rollback"] = "RUNNING"

        result = cluster.deploy(project, release, previous, log)
        with self.lock, self.sessions.begin() as db:
            current = db.get(Deployment, key)
            status = result["status"]
            if status == "SUCCESS":
                current.stages.update(Deploy="SUCCESS", Verify="SUCCESS")
            elif status == "ROLLED_BACK" and prior:
                current.stages["Rollback"] = "SUCCESS"
                current.rollback_id = prior.id
            else:
                status = "FAILED"
            current.url = result.get("url")
            current.finish(status, redact(result.get("error") or "", self.settings) or None)
