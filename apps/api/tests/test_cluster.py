"""Unit tests replace only Kubernetes and forwarding I/O; no real workloads."""

from uuid import uuid4

import pytest

from grid import cluster


@pytest.fixture
def project():
    return {"id": str(uuid4()), "repository": "org/sample-app", "environment": "staging"}


@pytest.fixture
def release():
    return {
        "image": "ghcr.io/org/sample-app",
        "digest": "sha256:" + "a" * 64,
        "sha": "a" * 40,
        "broken": False,
        "port": 8000,
        "health_path": "/health",
    }


def test_immutable_manifest(project, release, monkeypatch):
    monkeypatch.setenv("DEPLOYGRID_PULL_SECRET", "ghcr-read")
    service, deployment = cluster._workload(project, release)["items"]
    assert service["metadata"]["namespace"] == deployment["metadata"]["namespace"] == cluster.namespace(project)
    assert service["spec"]["type"] == "ClusterIP"
    pod = deployment["spec"]["template"]["spec"]
    assert pod["imagePullSecrets"] == [{"name": "ghcr-read"}]
    assert pod["automountServiceAccountToken"] is False
    assert pod["securityContext"]["runAsNonRoot"]
    app = pod["containers"][0]
    assert app["image"] == release["image"] + "@" + release["digest"]
    assert app["readinessProbe"]["httpGet"] == {"path": "/health", "port": "http"}
    assert app["securityContext"]["readOnlyRootFilesystem"]
    assert deployment["spec"]["strategy"]["rollingUpdate"]["maxUnavailable"] == 0


@pytest.mark.parametrize("change", [
    {"digest": "latest"}, {"image": "ghcr.io/other/package"},
    {"image": "kind-registry:5000/deploygrid/sample-app"},
    {"health_path": "//host:8000"}, {"sha": "main"}, {"port": 65536},
])
def test_deny_untrusted_inputs(project, release, change, monkeypatch):
    monkeypatch.setenv("DEPLOYGRID_LOCAL_SAMPLE", "true")
    with pytest.raises(ValueError):
        cluster._workload(project, release | change)


def test_local_image_is_opt_in(project, release, monkeypatch):
    project["repository"] = "local/sample-app"
    release["image"] = "kind-registry:5000/deploygrid/sample-app"
    monkeypatch.delenv("DEPLOYGRID_LOCAL_SAMPLE", raising=False)
    with pytest.raises(ValueError):
        cluster._workload(project, release)
    monkeypatch.setenv("DEPLOYGRID_LOCAL_SAMPLE", "true")
    monkeypatch.setenv("DEPLOYGRID_PULL_SECRET", "ghcr-read")
    manifest = cluster._workload(project, release | {"broken": True})
    pod = manifest["items"][1]["spec"]["template"]["spec"]
    assert "imagePullSecrets" not in pod
    app = pod["containers"][0]
    assert app["readinessProbe"]["httpGet"] == {"path": "/health", "port": "http"}
    assert {"name": "DEPLOYGRID_BROKEN", "value": "true"} in app["env"]


def test_reject_non_kind_context(monkeypatch):
    monkeypatch.setenv("DEPLOYGRID_CONTEXT", "production")
    with pytest.raises(ValueError):
        cluster._command("dg-app", "get", "pods")


def test_probe_diagnostic_filters_stale_pods_and_raw_messages(monkeypatch, project, release):
    container = cluster._workload(project, release)["items"][1]["spec"]["template"]["spec"]["containers"][0]

    def run(ns, *args, **kwargs):
        if args[1] == "pods":
            return cluster.json.dumps({"items": [
                {"metadata": {"name": "app-old", "uid": "old"}, "spec": {"containers": [{"image": "other"}]}},
                {"metadata": {"name": "app-new", "uid": "new"}, "spec": {"containers": [container]}},
            ]})
        assert "--field-selector=reason=Unhealthy,involvedObject.uid=new" in args
        return cluster.json.dumps({"items": [
            {"message": "Readiness probe failed: HTTP probe failed with statuscode: 503. private diagnostic"},
        ]})

    monkeypatch.setattr(cluster, "_kubectl", run)
    assert cluster._probe_failure("dg-123", container) == "Readiness probe reported HTTP 503 on app-new."


def test_unknown_when_cluster_is_unreachable(monkeypatch, project):
    def offline(*args, **kwargs):
        raise cluster.RolloutError("unreachable")

    monkeypatch.setattr(cluster, "_kubectl", offline)
    metric = cluster.monitor(project)
    assert metric["health"] == "unknown"
    assert metric["replicas"] is metric["cpu"] is metric["url"] is None
    assert cluster.logs(project) == ""


@pytest.mark.parametrize("has_prior,recovery_ok,status", [
    (False, False, "FAILED"), (True, False, "FAILED"), (True, True, "ROLLED_BACK"),
])
def test_probe_failure_restores_only_verified_version(monkeypatch, project, release, has_prior, recovery_ok, status):
    applied = []
    events = []
    previous = release | {"digest": "sha256:" + "b" * 64}

    def run(ns, *args, data=None, **kwargs):
        if data and data["kind"] == "List":
            applied.append(data["items"][1])
        if args[0] == "rollout" and (len(applied) == 1 or not recovery_ok):
            raise cluster.RolloutError("Probe failed")
        if args[0] == "get":
            return cluster.json.dumps(applied[-1])

    monkeypatch.setattr(cluster, "_kubectl", run)
    monkeypatch.setattr(cluster, "_verify", lambda *_: "http://127.0.0.1:8080")
    result = cluster.deploy(project, release | {"broken": True}, previous if has_prior else None, events.append)
    assert result["status"] == status
    assert bool(result["url"]) == recovery_ok
    assert len(applied) == 1 + int(has_prior)
    assert applied[0]["spec"]["template"]["spec"]["containers"][0]["readinessProbe"]["httpGet"]["port"] == 1
    if has_prior:
        restored = applied[1]["spec"]["template"]["spec"]["containers"][0]
        assert restored["image"].endswith("@" + previous["digest"])
        assert restored["readinessProbe"]["httpGet"]["port"] == "http"
        assert any(line.startswith("Rolling back ") for line in events)


def test_reject_competing_update(monkeypatch, project, release):
    def run(ns, *args, **kwargs):
        if args[0] == "get":
            return '{"spec":{"template":{"spec":{"containers":[{"image":"other"}]}}}}'

    monkeypatch.setattr(cluster, "_kubectl", run)
    result = cluster.deploy(project, release, None, lambda _: None)
    assert result["status"] == "FAILED"
    assert "competing" in result["error"]
