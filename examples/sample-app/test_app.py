from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_home():
    assert client.get("/").json()["application"] == "DeployGrid sample"


def test_readiness(monkeypatch):
    monkeypatch.delenv("DEPLOYGRID_BROKEN", raising=False)
    assert client.get("/health").json() == {"status": "ok"}


def test_failure(monkeypatch):
    monkeypatch.setenv("DEPLOYGRID_BROKEN", "true")
    assert client.get("/health").status_code == 503


def test_drill_is_independent_of_normal_readiness(monkeypatch):
    monkeypatch.delenv("DEPLOYGRID_BROKEN", raising=False)
    monkeypatch.setenv("DEPLOYGRID_ENVIRONMENT", "development")
    assert client.get("/health/drill").status_code == 503
    assert client.get("/health").status_code == 200
    monkeypatch.setenv("DEPLOYGRID_ENVIRONMENT", "production")
    assert client.get("/health/drill").status_code == 404


def test_revision(monkeypatch):
    monkeypatch.setenv("DEPLOYGRID_SHA", "a" * 40)
    assert client.get("/version").json()["commit"] == "a" * 40
