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


def test_revision(monkeypatch):
    monkeypatch.setenv("DEPLOYGRID_SHA", "a" * 40)
    assert client.get("/version").json()["commit"] == "a" * 40
