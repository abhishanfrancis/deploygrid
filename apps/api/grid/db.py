"""Small persistent queue. A single Uvicorn process owns the worker and write lock."""

from datetime import UTC, datetime
from time import time
from uuid import uuid4

from sqlalchemy import Engine, JSON, ForeignKey, String, Text, UniqueConstraint, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.ext.mutable import MutableDict

from .schema import DeploymentView, ProjectView

FINISHED = {"SUCCESS", "FAILED", "CANCELLED", "ROLLED_BACK"}
LOCAL = {"DEPLOYING", "VERIFYING", "ROLLING_BACK"}
STEPS = ("Test", "Source scan", "Build", "Scan", "Publish", "Deploy", "Verify")


def uid() -> str:
    return str(uuid4())


def instant(seconds: float | None) -> datetime | None:
    return datetime.fromtimestamp(seconds, UTC) if seconds is not None else None


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(63), unique=True)
    config: Mapped[dict] = mapped_column(JSON)
    created: Mapped[float] = mapped_column(default=time)
    auto_since: Mapped[float] = mapped_column(default=time)
    push_cursor: Mapped[int] = mapped_column(default=0)

    def snapshot(self) -> dict:
        return {"id": self.id, "name": self.name, **self.config}

    def view(self, db: Session) -> ProjectView:
        latest = db.scalar(self.history())
        last = db.scalar(self.history().where(Deployment.status.in_(["SUCCESS", "ROLLED_BACK"])))
        return ProjectView(**self.snapshot(), created_at=instant(self.created),
                           latest_status=latest.status if latest else None,
                           last_deployed_at=instant(last.completed) if last else None)

    def history(self):
        return select(Deployment).where(Deployment.project_id == self.id).order_by(Deployment.started.desc())

    def active(self, db: Session) -> bool:
        return db.scalar(self.history().where(Deployment.status.not_in(FINISHED))) is not None


class Deployment(Base):
    __tablename__ = "deployments"
    __table_args__ = (UniqueConstraint("project_id", "run_id"),)
    id: Mapped[str] = mapped_column(String(80), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    snapshot: Mapped[dict] = mapped_column(JSON)
    sha: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="QUEUED")
    started: Mapped[float] = mapped_column(default=time, index=True)
    completed: Mapped[float | None]
    run_id: Mapped[int | None]
    release: Mapped[dict | None] = mapped_column(JSON)
    scan: Mapped[dict | None] = mapped_column(JSON)
    broken: Mapped[bool] = mapped_column(default=False)
    rollback_id: Mapped[str | None] = mapped_column(String(80))
    url: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    journal: Mapped[str] = mapped_column(Text, default="")
    stages: Mapped[dict] = mapped_column(MutableDict.as_mutable(JSON), default=lambda: dict.fromkeys(STEPS, "PENDING"))

    def record(self, message: str) -> None:
        self.journal = (self.journal + datetime.now(UTC).isoformat() + " " + message + "\n")[-65536:]

    def finish(self, status: str, error: str | None = None) -> None:
        self.status = status
        self.completed = time()
        self.error = error
        self.record(status + (" " + error if error else ""))
        for key, value in self.stages.items():
            if value == "RUNNING":
                self.stages[key] = "CANCELLED" if status == "CANCELLED" else "FAILED"
            elif value == "PENDING":
                self.stages[key] = "SKIPPED"

    def view(self) -> DeploymentView:
        release = self.release or {}
        repo = self.snapshot["repository"]
        return DeploymentView(
            id=self.id, project_id=self.project_id, project_name=self.snapshot["name"],
            repository=repo, branch=self.snapshot["branch"], sha=self.sha, message=self.message,
            status=self.status, environment=self.snapshot["environment"], target=self.snapshot["target"],
            started_at=instant(self.started), completed_at=instant(self.completed),
            duration_seconds=round(max(0, (self.completed or time()) - self.started), 2),
            image=release.get("image"), digest=release.get("digest"), url=self.url, error=self.error,
            run_url=f"https://github.com/{repo}/actions/runs/{self.run_id}" if self.run_id else None,
            stages=[{"name": name, "status": status} for name, status in self.stages.items()],
            scan=self.scan, rollback_id=self.rollback_id,
        )


class AuditEvent(Base):
    """Survives deletion. Contains no request body, user-supplied path or query string."""
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    actor: Mapped[str] = mapped_column(String(128))
    action: Mapped[str] = mapped_column(String(96))
    resource_id: Mapped[str | None] = mapped_column(String(80), index=True)
    http_status: Mapped[int]
    created: Mapped[float] = mapped_column(default=time, index=True)


def initialize(engine: Engine) -> None:
    """Upgrade the initial two-table SQLite layout by adding the audit trail."""
    with engine.begin() as connection:
        version = connection.exec_driver_sql("PRAGMA user_version").scalar_one()
        if version > 2:
            raise RuntimeError("The workspace database requires a newer DeployGrid server.")
        if version < 2:
            Base.metadata.create_all(connection)
            connection.exec_driver_sql("PRAGMA user_version = 2")
