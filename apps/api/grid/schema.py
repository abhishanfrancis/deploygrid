"""Public API and signed-in repository workflow boundaries."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

REPOSITORY = r"[A-Za-z0-9-]+/[A-Za-z0-9_][A-Za-z0-9._-]*"
Environment = Literal["development", "staging", "production"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(Input):
    username: str = Field(max_length=128)
    password: str = Field(max_length=1024)


class ProjectInput(Input):
    name: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9 _.-]{0,62}$")
    repository: str = Field(pattern=f"^{REPOSITORY}$", max_length=160)
    branch: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._/-]{0,199}$")
    dockerfile: str = Field(default="examples/sample-app/Dockerfile", pattern=r"^[a-zA-Z0-9_.-][a-zA-Z0-9_./-]{0,199}$")
    port: int = Field(default=8000, ge=1, le=65535)
    health_path: str = Field(default="/health", pattern=r"^/[a-zA-Z0-9_./-]{0,199}$")
    environment: Environment = "development"
    target: Literal["kind"] = "kind"
    auto_deploy: bool = False

    @field_validator("branch", "dockerfile", "health_path")
    @classmethod
    def validate_path(cls, value: str) -> str:
        if ".." in value or "//" in value or value.startswith("-") or "/./" in value:
            raise ValueError("Path must be normalized.")
        return value

    @field_validator("repository")
    @classmethod
    def normalize(cls, value: str) -> str:
        return value.lower()

    @model_validator(mode="after")
    def manual_production(self):
        if self.environment == "production" and self.auto_deploy:
            raise ValueError("Production requires manual confirmation.")
        return self


class ProjectView(ProjectInput):
    id: str
    created_at: datetime
    latest_status: str | None
    last_deployed_at: datetime | None


class Confirmation(Input):
    confirm_production: bool = False


class Dispatch(Confirmation):
    broken: bool = False


class Scan(BaseModel):
    model_config = ConfigDict(strict=True)
    critical: int = Field(ge=0)
    high: int = Field(ge=0)
    medium: int = Field(ge=0)
    low: int = Field(ge=0)
    passed: bool


class Release(BaseModel):
    sha: str = Field(pattern="^[0-9a-f]{40}$")
    image: str
    digest: str = Field(pattern="^sha256:[0-9a-f]{64}$")
    broken: bool = Field(strict=True)
    scan: Scan
    dockerfile: str
    environment: Environment


class Stage(BaseModel):
    name: str
    status: str


class DeploymentView(BaseModel):
    id: str
    project_id: str
    project_name: str
    repository: str
    branch: str
    sha: str
    message: str
    status: str
    environment: Environment
    target: str
    started_at: datetime
    completed_at: datetime | None
    duration_seconds: float
    image: str | None
    digest: str | None
    url: str | None
    error: str | None
    run_url: str | None
    stages: list[Stage]
    scan: Scan | None
    rollback_id: str | None


class Metric(BaseModel):
    project_id: str
    health: Literal["healthy", "unhealthy", "unknown"] = "unknown"
    replicas: int | None = None
    ready: int | None = None
    restarts: int | None = None
    cpu: str | float | None = None
    memory: str | float | None = None
    url: str | None = None
