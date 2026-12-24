"""DeployGrid API. Run one process bound to loopback behind the same-origin web proxy."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from threading import Lock, Thread
from time import monotonic, time
import os

from fastapi import APIRouter, Body, Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy import create_engine, delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from . import cluster
from .auth import Auth
from .config import Settings
from .db import FINISHED, LOCAL, AuditEvent, Deployment, Project, initialize
from .github import ACTIVE_STATUS, GitHub, GitHubError, redact, verify_release
from .schema import Confirmation, DeploymentView, Dispatch, Metric, ProjectInput, ProjectView
from .worker import Worker

PREFIX = "/api/v1"


def validation_message(exc: RequestValidationError | ValidationError) -> str:
    error = exc.errors()[0]
    field = ".".join(map(str, error["loc"]))
    return f"{field}: {error['msg']}" if field else error["msg"]


def create_app(settings: Settings, *, polling: bool = True) -> FastAPI:
    engine = create_engine(settings.database)
    sessions = sessionmaker(engine, expire_on_commit=False)
    auth = Auth(settings)
    github = GitHub(settings)
    worker = Worker(sessions, github)
    metrics = ThreadPoolExecutor(max_workers=4)
    cache: dict[str, tuple[float, tuple, dict]] = {}
    cache_lock = Lock()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        initialize(engine)
        worker.recover()
        thread = Thread(target=worker.run, name="deploygrid", daemon=True)
        if polling:
            thread.start()
        yield
        worker.stop.set()
        worker.wake.set()
        if polling:
            thread.join()
        metrics.shutdown()
        cluster.shutdown()
        github.client.close()
        engine.dispose()

    app = FastAPI(title="DeployGrid", version="1.0.0", lifespan=lifespan)
    app.state.worker = worker
    app.state.auth = auth
    app.state.sessions = sessions

    @app.middleware("http")
    async def same_origin(request: Request, call_next):
        # Block cross-site forms and requests from unapproved browser origins.
        origin = request.headers.get("origin")
        if request.method not in ("GET", "HEAD"):
            if ((origin and origin not in settings.origins) or request.headers.get("sec-fetch-site") == "cross-site"):
                return JSONResponse({"detail": "Origin is not trusted."}, status_code=403)
            if (request.method != "DELETE" and request.headers.get("content-length") != "0" and
                    request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json"):
                return JSONResponse({"detail": "Send an application/json body."}, status_code=415)
        response = await call_next(request)
        if request.method in {"POST", "DELETE", "PATCH"} and request.scope.get("route"):
            route = request.scope["route"].path
            if route.startswith(PREFIX) and response.status_code < 400:
                with sessions.begin() as db:
                    db.add(AuditEvent(actor=settings.username, action=request.method + " " + route,
                                      resource_id=request.path_params.get("key") or getattr(request.state, "created_id", None),
                                      http_status=response.status_code))
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(GitHubError)
    async def github_error(request: Request, error: GitHubError):
        return JSONResponse({"detail": str(error)}, status_code=error.status)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, error: RequestValidationError):
        return JSONResponse({"detail": validation_message(error)}, status_code=422)

    @app.exception_handler(IntegrityError)
    async def duplicate(request: Request, error: IntegrityError):
        return JSONResponse({"detail": "A record with that name or run already exists."}, status_code=409)

    @app.get(PREFIX + "/health")
    def health() -> dict:
        return {"status": "ok"}

    app.post(PREFIX + "/auth/login")(auth.login)
    private = APIRouter(prefix=PREFIX, dependencies=[Depends(auth.require)])
    private.post("/auth/logout")(auth.logout)

    @private.get("/auth/me")
    def me() -> dict:
        return {"username": settings.username}

    def connection() -> dict:
        data = {"connected": False, "login": None, "trusted_repos": settings.repositories,
                "trusted_branches": settings.branches, "workflow": settings.workflow,
                "allow_production": settings.production, "sync_errors": worker.sync_errors.copy()}
        try:
            data.update(login=github.request("/user")["login"], connected=True)
        except GitHubError as exc:
            data["error"] = str(exc)
        return data

    @private.get("/settings")
    def get_settings() -> dict:
        return connection()

    @private.get("/repositories")
    def repositories() -> list[dict]:
        # Direct fetch also supports selected private repositories in fine-grained token scope.
        return [github.repository(repo) for repo in settings.repositories]

    @private.get("/repositories/{owner}/{repo}/branches")
    def branches(owner: str, repo: str) -> list[dict]:
        name = f"{owner}/{repo}".lower()
        github.trust(name)
        result = []
        for branch in settings.branches:
            try:
                result.append(github.branch(name, branch))
            except GitHubError as exc:
                if exc.status != 404:
                    raise
        return result

    def project(db: Session, key: str) -> Project:
        row = db.get(Project, key)
        if not row:
            raise HTTPException(404, "Project not found.")
        return row

    def deployment(db: Session, key: str) -> Deployment:
        row = db.get(Deployment, key)
        if not row:
            raise HTTPException(404, "Deployment not found.")
        return row

    def validate_project(data: ProjectInput) -> None:
        github.trust(data.repository, data.branch)
        if data.environment == "production" and not settings.production:
            raise HTTPException(403, "Production is disabled by server policy.")
        github.branch(data.repository, data.branch)

    def available(row: Project, db: Session) -> None:
        if row.active(db):
            raise HTTPException(409, "A deployment is already active for this project.")

    @private.get("/audit")
    def audit(limit: int = 100, offset: int = 0) -> list[dict]:
        if not 1 <= limit <= 500 or offset < 0:
            raise HTTPException(422, "Use limit 1–500 and offset ≥ 0.")
        with sessions() as db:
            query = select(AuditEvent).order_by(AuditEvent.created.desc()).limit(limit).offset(offset)
            return [{"id": e.id, "actor": e.actor, "action": e.action, "resource_id": e.resource_id,
                     "status": e.http_status, "timestamp": e.created} for e in db.scalars(query)]

    @private.get("/projects")
    def projects() -> list[ProjectView]:
        with sessions() as db:
            return [row.view(db) for row in db.scalars(select(Project).order_by(Project.created.desc()))]

    @private.get("/projects/{key}")
    def get_project(key: str) -> ProjectView:
        with sessions() as db:
            return project(db, key).view(db)

    @private.post("/projects", status_code=201)
    def create(data: ProjectInput, request: Request) -> ProjectView:
        validate_project(data)
        with worker.lock, sessions.begin() as db:
            row = Project(name=data.name, config=data.model_dump(exclude={"name"}))
            db.add(row)
            db.flush()
            request.state.created_id = row.id
            return row.view(db)

    @private.patch("/projects/{key}")
    def update(key: str, changes: dict) -> ProjectView:
        with worker.lock, sessions.begin() as db:
            row = project(db, key)
            available(row, db)
            try:
                data = ProjectInput.model_validate({"name": row.name, **row.config, **changes})
            except ValidationError as exc:
                raise HTTPException(422, validation_message(exc)) from None
            if db.scalar(row.history()):
                for field in ("repository", "environment"):
                    if row.config[field] != getattr(data, field):
                        raise HTTPException(409, "Create a separate project for a different repository or environment.")
            validate_project(data)
            row.name = data.name
            config = data.model_dump(exclude={"name"})
            if config != row.config:
                row.auto_since, row.push_cursor = time(), 0
            row.config = config
            db.flush()
            return row.view(db)

    @private.delete("/projects/{key}", status_code=204)
    def remove(key: str) -> Response:
        with worker.lock, sessions.begin() as db:
            row = project(db, key)
            available(row, db)
            db.execute(delete(Deployment).where(Deployment.project_id == key))
            db.delete(row)
            worker.sync_errors.pop(key, None)
        with cache_lock:
            cache.pop(key, None)
        cluster.disconnect(row.snapshot())
        return Response(status_code=204)

    def authorize(row: Project, options: Confirmation, db: Session) -> None:
        available(row, db)
        if row.config["environment"] == "production" and not (settings.production and options.confirm_production):
            raise HTTPException(403, "Production requires explicit confirmation and server authorization.")

    @private.post("/projects/{key}/deploy", status_code=202)
    def dispatch(key: str, options: Dispatch = Body(default_factory=Dispatch)) -> DeploymentView:
        with worker.lock, sessions.begin() as db:
            row = project(db, key)
            authorize(row, options, db)
            if options.broken and row.config["environment"] == "production":
                raise HTTPException(403, "Readiness drills are disabled in production.")
            if row.config["repository"] == "local/sample-app":
                if os.getenv("DEPLOYGRID_LOCAL_SAMPLE") != "true":
                    raise HTTPException(403, "Local sample builds are disabled.")
                from scripts.local_release import enqueue

                try:
                    local_run = enqueue(db, row, options.broken)
                except (ValueError, OSError, RuntimeError) as exc:
                    raise HTTPException(409, "Check local sample mode, clean source and prior health.") from exc
                local_run.status = "QUEUED"
                local_run.record("Queued by the local console.")
                worker.wake.set()
                return local_run.view()
            head = github.branch(row.config["repository"], row.config["branch"])
            run = Deployment(project_id=key, snapshot=row.snapshot(), sha=head["sha"],
                             message=head["message"], broken=options.broken)
            db.add(run)
            db.flush()
            try:
                run.run_id = github.dispatch(run)
                run.record(f"Dispatched workflow run {run.run_id} for {run.sha}.")
            except GitHubError as exc:
                run.finish("FAILED", str(exc))
            result = run.view()
        worker.wake.set()
        return result

    @private.get("/deployments")
    def history(project_id: str | None = None, limit: int = 200, offset: int = 0) -> list[DeploymentView]:
        if not 1 <= limit <= 500 or offset < 0:
            raise HTTPException(422, "Use limit 1–500 and offset ≥ 0.")
        with sessions() as db:
            query = project(db, project_id).history() if project_id else select(Deployment).order_by(Deployment.started.desc())
            return [row.view() for row in db.scalars(query.offset(offset).limit(limit))]

    @private.get("/deployments/{key}")
    def detail(key: str) -> DeploymentView:
        with sessions() as db:
            return deployment(db, key).view()

    @private.post("/deployments/{key}/cancel", status_code=202)
    def cancel(key: str) -> DeploymentView:
        with worker.lock, sessions.begin() as db:
            run = deployment(db, key)
            if run.status in FINISHED | LOCAL:
                raise HTTPException(409, "Only a queued or running Actions workflow can be cancelled.")
            if run.run_id and not run.rollback_id:
                repo = run.snapshot["repository"]
                github.trust(repo, run.snapshot["branch"])
                github.request(f"/repos/{repo}/actions/runs/{run.run_id}/cancel", body={})
            run.finish("CANCELLED", "Cancelled locally. Check GitHub for the final workflow conclusion.")
            return run.view()

    @private.post("/deployments/{key}/rollback", status_code=202)
    def rollback(key: str, options: Confirmation = Body(default_factory=Confirmation)) -> DeploymentView:
        with worker.lock, sessions.begin() as db:
            selected = deployment(db, key)
            row = project(db, selected.project_id)
            authorize(row, options, db)
            if selected.status != "SUCCESS" or selected.broken or not selected.release:
                raise HTTPException(409, "Choose a verified successful release.")
            if selected.snapshot["repository"] != "local/sample-app":
                github.trust(selected.snapshot["repository"], selected.snapshot["branch"])
            release = verify_release(selected.release, selected)
            stages = dict.fromkeys(ACTIVE_STATUS, "SKIPPED")
            stages.update(Deploy="PENDING", Verify="PENDING")
            run = Deployment(project_id=row.id, snapshot=selected.snapshot, sha=selected.sha, message=selected.message,
                             scan=selected.scan, release=release, rollback_id=key, stages=stages)
            db.add(run)
            db.flush()
            run.record(f"Requested restoration of verified release {key}.")
            result = run.view()
        worker.wake.set()
        return result

    @private.get("/deployments/{key}/logs")
    def logs(key: str) -> dict:
        with sessions() as db:
            run = deployment(db, key)
            notice = "Actions logs are available after the workflow finishes. Runtime shows the current workload."
            if run.snapshot["repository"] == "local/sample-app":
                notice = "Local Docker, Trivy and Kind run. Runtime shows the current workload."
            output = ""
            if run.run_id and run.completed:
                try:
                    github.trust(run.snapshot["repository"])
                    output = github.logs(run)
                except GitHubError:
                    notice = "Open the Actions run for unavailable or expired logs. Runtime shows the current workload."
            runtime = redact(cluster.logs(run.snapshot), settings)
            return {"logs": redact(run.journal, settings) + output, "runtime": runtime, "notice": notice}

    def metric(request: tuple[dict, tuple]) -> dict:
        snapshot, version = request
        key = snapshot["id"]
        with cache_lock:
            if key in cache and cache[key][0] > monotonic() and cache[key][1] == version:
                return cache[key][2]
        data = cluster.monitor(snapshot)
        with cache_lock:
            cache[key] = monotonic() + 4, version, data
        return data

    @private.get("/monitoring")
    def monitoring() -> list[Metric]:
        with sessions() as db:
            # A rollout can replace the loopback forward before the four-second cache expires.
            snapshots = []
            for project_row in db.scalars(select(Project)):
                last = db.scalar(project_row.history())
                version = (last.id, last.status) if last else ()
                snapshots.append((project_row.snapshot(), version))
        return list(metrics.map(metric, snapshots))

    app.include_router(private)
    return app
