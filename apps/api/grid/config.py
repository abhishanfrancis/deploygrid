"""Single-user server configuration. Tokens never enter persistent project data."""

import os
import re
from dataclasses import dataclass, field

from dotenv import load_dotenv

from .schema import REPOSITORY


def values(key: str, default: str = "") -> tuple[str, ...]:
    return tuple(dict.fromkeys(value.strip() for value in os.getenv(key, default).split(",") if value.strip()))


@dataclass(frozen=True)
class Settings:
    username: str
    password: str = field(repr=False)
    token: str = field(repr=False)
    database: str = field(repr=False)
    repositories: tuple[str, ...]
    branches: tuple[str, ...]
    origins: tuple[str, ...]
    workflow: str
    secure: bool
    production: bool
    interval: int

    @classmethod
    def load(cls) -> "Settings":
        load_dotenv(".env", interpolate=False)
        password = os.getenv("DEPLOYGRID_PASSWORD", "")
        if len(password.strip()) < 12:
            raise RuntimeError("Set DEPLOYGRID_PASSWORD to a unique value of 12+ characters.")
        repositories = tuple(name.lower() for name in values("DEPLOYGRID_REPOS"))
        if not all(re.fullmatch(REPOSITORY, name) for name in repositories):
            raise RuntimeError("DEPLOYGRID_REPOS must contain comma-separated owner/repository names.")
        workflow = os.getenv("DEPLOYGRID_WORKFLOW", "deploygrid.yml")
        if not re.fullmatch(r"[\w.-]+\.ya?ml", workflow):
            raise RuntimeError("DEPLOYGRID_WORKFLOW must be a workflow filename.")
        return cls(
            username=os.getenv("DEPLOYGRID_USERNAME", "admin"),
            password=password,
            token=os.getenv("DEPLOYGRID_GITHUB_TOKEN", os.getenv("GITHUB_PAT_TOKEN", "")).strip(),
            database=os.getenv("DEPLOYGRID_DB", "sqlite:///deploygrid.db"),
            repositories=repositories,
            branches=values("DEPLOYGRID_BRANCHES", "main"),
            origins=values("DEPLOYGRID_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"),
            workflow=workflow,
            secure=os.getenv("DEPLOYGRID_SECURE_COOKIE", "false").lower() == "true",
            production=os.getenv("DEPLOYGRID_ALLOW_PRODUCTION", "false").lower() == "true",
            interval=max(5, int(os.getenv("DEPLOYGRID_POLL_SECONDS", "10"))),
        )
