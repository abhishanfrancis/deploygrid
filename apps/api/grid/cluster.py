"""Local Kind worker. Only validated release coordinates reach the workload template."""

import atexit
import json
import os
import re
import subprocess
from collections.abc import Callable
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from queue import Empty, Queue
from threading import Lock, Thread
from time import sleep
from uuid import UUID

import yaml

_TEMPLATE = Path(__file__).resolve().parents[3] / "infrastructure/kubernetes/workload.yaml"
_FORWARDS: dict[str, tuple[subprocess.Popen, int]] = {}
_LOCK = Lock()


class RolloutError(Exception):
    """Operator-safe failure. Never surface raw kubectl diagnostics or manifests."""


def namespace(project: dict) -> str:
    return "dg-" + UUID(project["id"]).hex


def _kubectl_env() -> dict:
    return {name: value for name, value in os.environ.items()
            if not name.upper().startswith(("DEPLOYGRID_", "GITHUB_", "GH_", "AZURE_", "ARM_", "TF_VAR_"))}


def _command(ns: str, *args: str) -> list[str]:
    context = os.getenv("DEPLOYGRID_CONTEXT", "kind-deploygrid")
    if not re.fullmatch(r"kind-[A-Za-z0-9._-]+", context):
        raise ValueError("Only a dedicated Kind context is supported.")
    return ["kubectl", "--context", context, "--namespace", ns, *args]


def _kubectl(ns: str, *args: str, data: dict | None = None, timeout: int = 10) -> str:
    try:
        result = subprocess.run(
            _command(ns, *args), env=_kubectl_env(),
            input=json.dumps(data) if data else None,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise RolloutError("kubectl is missing from the API process PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RolloutError(f"kubectl {args[0]} timed out.") from exc
    if result.returncode:
        if args[0] == "rollout":
            raise RolloutError("Rollout did not reach readiness. Check image pulls and pod probes.")
        raise RolloutError(f"kubectl {args[0]} failed. Check Kind context, access and namespace {ns}.")
    return result.stdout


def _workload(project: dict, release: dict) -> dict:
    repository = project["repository"].lower()
    image = "ghcr.io/" + repository
    if repository == "local/sample-app" and os.getenv("DEPLOYGRID_LOCAL_SAMPLE") == "true":
        image = "kind-registry:5000/deploygrid/sample-app"
    if image != release["image"] or not re.fullmatch(r"sha256:[0-9a-f]{64}", release["digest"]):
        raise ValueError("A verified repository image and immutable digest are required.")
    if not re.fullmatch(r"[0-9a-f]{40}", release["sha"]):
        raise ValueError("Invalid revision.")
    port = release["port"]
    path = release["health_path"]
    if not 1 <= port <= 65535 or not re.fullmatch(r"/[a-zA-Z0-9_./-]{0,199}", path):
        raise ValueError("Invalid probe settings.")

    deployment, service = yaml.safe_load_all(_TEMPLATE.read_text(encoding="utf8"))
    for resource in (deployment, service):
        resource["metadata"]["namespace"] = namespace(project)
    pod = deployment["spec"]["template"]["spec"]
    secret = pull_secret()
    if secret and image.startswith("ghcr.io/"):
        pod["imagePullSecrets"] = [{"name": secret}]
    container = pod["containers"][0]
    container["image"] = image + "@" + release["digest"]
    container["ports"][0]["containerPort"] = port
    container["env"] = [
        {"name": "DEPLOYGRID_SHA", "value": release["sha"]},
        {"name": "DEPLOYGRID_ENVIRONMENT", "value": project["environment"]},
        {"name": "DEPLOYGRID_BROKEN", "value": str(release["broken"]).lower()},
    ]
    container["livenessProbe"]["httpGet"]["path"] = path
    container["readinessProbe"]["httpGet"]["path"] = path
    if release["broken"] and repository != "local/sample-app":
        # The bundled sample returns HTTP 503. Generic services may ignore
        # the fault flag, so explicitly probe a closed port for that drill.
        container["readinessProbe"]["httpGet"]["port"] = 2 if port == 1 else 1
    return {"apiVersion": "v1", "kind": "List", "items": [service, deployment]}


def _stop(ns: str) -> None:
    current = _FORWARDS.pop(ns, None)
    if current:
        process = current[0]
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)


def disconnect(project: dict) -> None:
    """Release the local preview port. Workloads are owned by the operator."""
    with _LOCK:
        _stop(namespace(project))


@atexit.register
def shutdown() -> None:
    with _LOCK:
        for ns in list(_FORWARDS):
            _stop(ns)


def _forward(ns: str) -> int:
    """Ask kubectl to bind a free loopback port, without a port allocation race."""
    with _LOCK:
        current = _FORWARDS.get(ns)
        if current and current[0].poll() is None:
            return current[1]
        process = subprocess.Popen(
            _command(ns, "port-forward", "--address", "127.0.0.1", "service/app", ":80"),
            env=_kubectl_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", errors="replace",
        )
        first_line: Queue[str] = Queue()

        def consume() -> None:
            # Drain subsequent connection notices as long as the tunnel lives.
            with process.stdout as stream:
                first_line.put(stream.readline())
                for _ in stream:
                    pass

        Thread(target=consume, daemon=True).start()
        try:
            match = re.match(r"Forwarding from 127\.0\.0\.1:(\d+) ->", first_line.get(timeout=8))
            if not match:
                raise RolloutError("Cannot open a local port to service/app.")
        except (Empty, RolloutError) as exc:
            process.terminate()
            process.wait(timeout=5)
            raise RolloutError("Local service forwarding failed.") from exc
        port = int(match.group(1))
        _FORWARDS[ns] = process, port
        return port


def _verify(ns: str, path: str) -> str:
    for _ in range(3):
        port = _forward(ns)
        # Do not send loopback traffic to a configured HTTP proxy or follow redirects.
        conn = HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            conn.request("GET", path)
            if 200 <= conn.getresponse().status < 300:
                return f"http://127.0.0.1:{port}"
        except (OSError, HTTPException):
            pass
        finally:
            conn.close()
        sleep(0.5)
    raise RolloutError("HTTP verification failed at the configured health path.")


def _probe_failure(ns: str, container: dict) -> str | None:
    # Only report an HTTP code for the current pod. An event message may
    # contain application-controlled text or belong to an older rollout.
    try:
        pods = json.loads(_kubectl(ns, "get", "pods", "-l", "app=app", "-o", "json", timeout=5))
        wanted = {entry["name"]: entry["value"] for entry in container["env"]}
        for pod in pods.get("items", []):
            app = pod["spec"]["containers"][0]
            if app["image"] != container["image"] or pod["metadata"].get("deletionTimestamp"):
                continue
            actual = {entry["name"]: entry.get("value") for entry in app.get("env", [])}
            if not wanted.items() <= actual.items():
                continue
            uid = pod["metadata"]["uid"]
            events = _kubectl(ns, "get", "events", "--field-selector=reason=Unhealthy,involvedObject.uid=" + uid,
                               "-o", "json", timeout=5)
            for event in json.loads(events).get("items", []):
                match = re.search(r"Readiness probe failed: HTTP probe failed with statuscode: (\d{3})",
                                  event.get("message", ""))
                if match:
                    return f"Readiness probe reported HTTP {match.group(1)} on {pod['metadata']['name']}."
    except (RolloutError, ValueError, OSError, KeyError):
        pass
    return None


def _rollout(ns: str, manifest: dict, log: Callable[[str], None]) -> str:
    container = manifest["items"][1]["spec"]["template"]["spec"]["containers"][0]
    image = container["image"]
    log(f"Applying {image} in {ns}")
    _kubectl(ns, "apply", "--server-side", "--field-manager=deploygrid", "-f", "-", data=manifest, timeout=30)
    deadline = int(os.getenv("DEPLOYGRID_TIMEOUT_SECONDS", "90"))
    if any(item["name"] == "DEPLOYGRID_BROKEN" and item["value"] == "true" for item in container["env"]):
        deadline = min(deadline, 30)
    log(f"Verifying rollout and HTTP readiness (rollout timeout {deadline}s)")
    try:
        _kubectl(ns, "rollout", "status", "deployment/app", f"--timeout={deadline}s", timeout=deadline + 10)
    except RolloutError:
        detail = _probe_failure(ns, container)
        if detail:
            log(detail)
        raise
    live = json.loads(_kubectl(ns, "get", "deployment/app", "-o", "json"))
    if live["spec"]["template"]["spec"]["containers"][0]["image"] != image:
        raise RolloutError("A competing update changed the desired image.")
    with _LOCK:
        _stop(ns)
    url = _verify(ns, container["readinessProbe"]["httpGet"]["path"])
    log(f"Verified {image} via {url}")
    return url


def pull_secret() -> str:
    secret = os.getenv("DEPLOYGRID_PULL_SECRET", "")
    if secret and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,61}[a-z0-9]|[a-z0-9]", secret):
        raise ValueError("Use a DNS label for the pull secret name.")
    return secret


def ensure_namespace(ns: str) -> None:
    namespace_manifest = {
        "apiVersion": "v1",
        "kind": "Namespace",
        "metadata": {
            "name": ns,
            "labels": {
                "app.kubernetes.io/managed-by": "deploygrid",
                "pod-security.kubernetes.io/enforce": "restricted",
            },
        },
    }
    _kubectl(ns, "apply", "--server-side", "--field-manager=deploygrid", "-f", "-", data=namespace_manifest)


def deploy(project: dict, release: dict, previous: dict | None, log: Callable[[str], None]) -> dict:
    """Only report a restoration after reapplying and verifying the prior digest."""
    ns = namespace(project)
    manifest = _workload(project, release)
    if not 5 <= int(os.getenv("DEPLOYGRID_TIMEOUT_SECONDS", "90")) <= 900:
        raise ValueError("Use a deployment timeout between 5 and 900 seconds.")
    ensure_namespace(ns)
    try:
        url = _rollout(ns, manifest, log)
        return {"status": "SUCCESS", "url": url, "error": None}
    except (RolloutError, OSError) as exc:
        error = str(exc)
        log(error)
    if previous and not previous["broken"]:
        log(f"Rolling back to {previous['digest']}")
        try:
            url = _rollout(ns, _workload(project, previous), log)
            return {"status": "ROLLED_BACK", "url": url, "error": error}
        except (RolloutError, OSError, ValueError) as exc:
            error += f" Rollback failed: {exc}"
            log(f"Rollback failed: {exc}")
    return {"status": "FAILED", "url": None, "error": error}


def monitor(project: dict) -> dict:
    result = {"project_id": project["id"], "health": "unknown", "replicas": None, "ready": None,
              "restarts": None, "cpu": None, "memory": None, "url": None}
    ns = namespace(project)
    try:
        items = json.loads(_kubectl(ns, "get", "deployment,pods", "-o", "json", timeout=5))["items"]
        deployment = next(i for i in items if i["kind"] == "Deployment" and i["metadata"]["name"] == "app")
        pods = [i for i in items if i["kind"] == "Pod" and i["metadata"].get("labels", {}).get("app") == "app"]
        status = deployment.get("status", {})
        restarts = sum(c["restartCount"] for p in pods for c in p["status"].get("containerStatuses", []))
        result.update(replicas=deployment["spec"]["replicas"], ready=status.get("readyReplicas", 0),
                      restarts=restarts if pods else None, health="unhealthy")
        if result["ready"]:
            container = deployment["spec"]["template"]["spec"]["containers"][0]
            result["url"] = _verify(ns, container["readinessProbe"]["httpGet"]["path"])
            result["health"] = "healthy"
        usage = _kubectl(ns, "top", "pods", "-l", "app=app", "--no-headers", timeout=3).splitlines()
        # One replica. Do not attribute a second pod's usage during a rolling update.
        if len(usage) == 1 and len(usage[0].split()) == 3:
            _, result["cpu"], result["memory"] = usage[0].split()
    except StopIteration:
        disconnect(project)
    except (OSError, ValueError, RolloutError):
        pass
    return result


def logs(project: dict) -> str:
    try:
        return _kubectl(namespace(project), "logs", "-l", "app=app", "--timestamps", "--prefix",
                        "--tail=100", "--limit-bytes=32768", timeout=8)[-32768:]
    except (OSError, RolloutError):
        return ""
