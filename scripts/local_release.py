"""Build and deliver the trusted bundled sample to a single-node local Kind cluster."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from time import monotonic

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from scripts.scan import evaluate

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "apps/api"))

from grid.config import Settings
from grid.db import Deployment, Project, initialize
from grid.github import GitHub, verify_release
from grid.schema import ProjectInput
from grid.worker import Worker

IMAGE = "kind-registry:5000/deploygrid/sample-app"
REPOSITORY = "local/sample-app"
REGISTRY = "registry:2@sha256:a3d8aaa63ed8681a604f1dea0aa03f100d5895b6a58ace528858a7b332415373"


def child_environment() -> dict:
    # Docker, Git, Trivy and the bundled tests do not need control-plane credentials.
    return {k: v for k, v in os.environ.items()
            if not k.upper().startswith(("DEPLOYGRID_", "GITHUB_", "GH_", "AZURE_", "ARM_", "TF_VAR_"))}


def command(*args: str) -> str:
    result = subprocess.run(args, cwd=ROOT, env=child_environment(), capture_output=True, text=True, errors="replace", timeout=600)
    if result.returncode:
        # Keep raw build diagnostics in the operator console only.
        print(result.stdout[-1500:], result.stderr[-2000:], file=sys.stderr)
        raise RuntimeError(f"{args[0]} {args[1]} returned {result.returncode}")
    return result.stdout.strip()


def registry() -> None:
    node = "deploygrid-control-plane"
    label = '{{index .Config.Labels "io.x-k8s.kind.cluster"}}'
    if command("docker", "inspect", "-f", label, node) != "deploygrid":
        raise RuntimeError("Expected a local single-node Kind cluster named deploygrid")
    if "kind-registry" not in command("docker", "ps", "-a", "--format", "{{.Names}}").splitlines():
        command("docker", "run", "-d", "--name", "kind-registry", "--network", "kind", REGISTRY)
    running = command("docker", "inspect", "--format", "{{.State.Running}}", "kind-registry")
    if running != "true":
        raise RuntimeError("Start the dedicated kind-registry container first")
    if not re.fullmatch(r"(5000/tcp -> 127\.0\.0\.1:\d+)?", command("docker", "port", "kind-registry")):
        raise RuntimeError("Expected a private Docker registry")


def publish(tag: str) -> str:
    # The Docker Desktop daemon and host have different loopback interfaces.
    # Feed the scanned image to the node over stdin, then publish from inside Kind.
    node = "deploygrid-control-plane"
    ctr = ["docker", "exec", node, "ctr", "-n", "k8s.io", "images"]
    with tempfile.TemporaryFile() as archive:
        subprocess.run(["docker", "save", tag], stdout=archive, env=child_environment(), check=True, timeout=120)
        archive.seek(0)
        subprocess.run(["docker", "exec", "-i", node, "ctr", "-n", "k8s.io", "images",
                        "import", "--local", "--no-unpack", "-"], stdin=archive, env=child_environment(), check=True, timeout=120)
    lines = command(*ctr, "ls").splitlines()
    digest = next(line.split()[2] for line in lines if line.startswith(tag + " "))
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise RuntimeError("Invalid imported manifest digest")
    command(*ctr, "push", "--plain-http", tag)
    command(*ctr, "pull", "--plain-http", IMAGE + "@" + digest)
    return digest


def revision() -> tuple[str, str]:
    if os.getenv("DEPLOYGRID_LOCAL_SAMPLE") != "true" or os.getenv("DEPLOYGRID_CONTEXT", "kind-deploygrid") != "kind-deploygrid":
        raise ValueError("Enable DEPLOYGRID_LOCAL_SAMPLE=true for the local kind-deploygrid context.")
    if command("git", "status", "--porcelain", "--", "examples/sample-app", "scripts/scan.py"):
        raise ValueError("Commit sample and scan policy changes first to record an accurate revision.")
    return command("git", "rev-parse", "HEAD"), command("git", "branch", "--show-current") or "detached"


def enqueue(db, project, broken: bool) -> Deployment:
    sha, branch = revision()
    expected = ProjectInput(name=project.name, repository=REPOSITORY, branch=project.config["branch"])
    if project.config != expected.model_dump(exclude={"name"}):
        raise ValueError("Use the trusted sample defaults for local delivery.")
    if broken and not db.scalar(project.history().where(Deployment.status == "SUCCESS")):
        raise ValueError("Verify a healthy release before trying recovery.")
    snapshot = project.snapshot()
    snapshot["branch"] = branch
    message = "Exercise HTTP 503 recovery" if broken else command("git", "log", "-1", "--format=%s")
    row = Deployment(project_id=project.id, snapshot=snapshot, sha=sha,
                     message=message, broken=broken, status="DEPLOYING")
    db.add(row)
    db.flush()
    row.record("Local sample delivery via Docker and Kind. Private registry on the Kind network.")
    return row


def pipeline(sessions, key: str):
    trivy = shutil.which("trivy") or str(ROOT / ".tools/trivy/trivy.exe")
    with sessions() as db:
        row = db.get(Deployment, key)
    if row.snapshot["repository"] != REPOSITORY or row.snapshot["dockerfile"] != "examples/sample-app/Dockerfile":
        raise RuntimeError("Local delivery is restricted to the sample Dockerfile")
    registry()
    if revision()[0] != row.sha:
        raise RuntimeError("Revision changed after dispatch")
    tag = IMAGE + ":" + row.sha + "-" + key[:8]
    cache = str(ROOT / ".tools/cache")

    def stage(name, action):
        with sessions.begin() as db:
            current = db.get(Deployment, key)
            current.stages[name] = "RUNNING"
            current.record(name + " started locally.")
        print(name, flush=True)
        start = monotonic()
        value = action()
        with sessions.begin() as db:
            current = db.get(Deployment, key)
            current.stages[name] = "SUCCESS"
            current.record(f"{name} passed in {monotonic() - start:.2f}s.")
        return value

    stage("Test", lambda: command(sys.executable, "-m", "pytest", "-q", "examples/sample-app", "tests/test_policy.py"))
    stage("Source scan", lambda: command(trivy, "fs", "--cache-dir", cache, "--scanners", "secret",
                                         "--exit-code", "1", "--no-progress", "examples/sample-app"))
    stage("Build", lambda: command("docker", "build", "--provenance=false", "-f", row.snapshot["dockerfile"],
                                   "--build-arg", "REVISION=" + row.sha, "-t", tag, "."))

    def scan():
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "image.json"
            command(trivy, "image", "--cache-dir", cache, "--image-src", "docker", "--scanners", "vuln",
                    "--format", "json", "--output", str(report), "--no-progress", tag)
            summary = evaluate(json.loads(report.read_bytes()), os.getenv("DEPLOYGRID_BLOCK_AT", "high"))
            with sessions.begin() as db:
                current = db.get(Deployment, key)
                current.scan = summary
                current.record("Trivy image findings " + json.dumps(summary))
            if not summary["passed"]:
                raise RuntimeError("Trivy policy blocked publication")
            return summary

    summary = stage("Scan", scan)
    digest = stage("Publish", lambda: publish(tag))
    with sessions.begin() as db:
        current = db.get(Deployment, key)
        current.release = verify_release({
            "sha": row.sha, "image": IMAGE, "digest": digest, "broken": row.broken,
            "environment": row.snapshot["environment"], "dockerfile": row.snapshot["dockerfile"],
            "scan": summary,
        }, current)
        current.record("Published and pre-pulled the local registry digest " + digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--broken", action="store_true", help="Exercise a real HTTP 503 readiness failure")
    args = parser.parse_args()
    os.chdir(ROOT)
    settings = Settings.load()
    _, branch = revision()
    engine = create_engine(settings.database)
    initialize(engine)
    sessions = sessionmaker(engine, expire_on_commit=False)
    github = GitHub(settings)
    worker = Worker(sessions, github)
    with sessions.begin() as db:
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
        project = db.scalar(select(Project).where(Project.name == "sample-app"))
        config = ProjectInput(name="sample-app", repository=REPOSITORY, branch=branch)
        if not project:
            project = Project(name=config.name, config=config.model_dump(exclude={"name"}))
            db.add(project)
            db.flush()
        if project.config["repository"] != REPOSITORY or project.active(db):
            parser.error("Project name in use or a deployment is still running.")
        key = enqueue(db, project, args.broken).id
    print("Deployment", key, flush=True)
    try:
        pipeline(sessions, key)
        worker.rollout(key)
    except Exception as exc:
        worker.fail(key, f"Local delivery stopped ({type(exc).__name__}). See operator terminal.")
        raise
    finally:
        github.client.close()
    with sessions() as db:
        current = db.get(Deployment, key)
        print(current.journal)
        print("Total seconds:", current.view().duration_seconds)
        if current.status != ("ROLLED_BACK" if args.broken else "SUCCESS"):
            sys.exit("Unexpected outcome. Inspect the deployment journal.")


if __name__ == "__main__":
    main()
