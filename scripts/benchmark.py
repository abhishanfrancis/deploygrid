"""Measure loopback requests against the operator's verified sample after a rollout."""
from statistics import mean, median, quantiles
from time import perf_counter

import httpx

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/api"))
from grid.config import Settings

settings = Settings.load()
with httpx.Client(base_url="http://127.0.0.1:8000/api/v1", timeout=30, trust_env=False) as api:
    credentials = {"username": settings.username, "password": settings.password}
    api.post("/auth/login", json=credentials).raise_for_status()
    try:
        sample = next(project for project in api.get("/projects").raise_for_status().json()
                      if project["repository"] == "local/sample-app")
        releases = api.get("/deployments", params={"project_id": sample["id"]}).raise_for_status().json()
        for row in reversed(releases):
            print(row["sha"][:7], row["status"], row["duration_seconds"], row["scan"], (row["digest"] or "")[:19])
        metrics = api.get("/monitoring").raise_for_status().json()
        url = next(item["url"] for item in metrics if item["project_id"] == sample["id"])
        assert url and url.startswith("http://127.0.0.1:")
        with httpx.Client(base_url=url, timeout=5, trust_env=False) as live:
            verified = next(row for row in releases if row["status"] == "SUCCESS")
            assert live.get("/version").raise_for_status().json()["commit"] == verified["sha"]
            for client, path in [(api, "/projects"), (live, "/health")]:
                client.get(path).raise_for_status()
                samples = []
                for _ in range(100):
                    start = perf_counter()
                    response = client.get(path).raise_for_status()
                    samples.append((perf_counter() - start) * 1000)
                p95 = quantiles(samples, n=20, method="inclusive")[18]
                print(f"{path}: {len(samples)} HTTP 200s, mean {mean(samples):.2f}, median {median(samples):.2f}, p95 {p95:.2f} ms")
    finally:
        api.post("/auth/logout", json={}).raise_for_status()
