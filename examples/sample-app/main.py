"""DeployGrid canary. The readiness switch exists only for the recovery exercise."""
import os

from fastapi import FastAPI, HTTPException

app = FastAPI(title="DeployGrid sample")


@app.get("/")
def index():
    return {"application": "DeployGrid sample", "tagline": "Build. Deploy. Scale."}


@app.get("/health")
def health():
    if os.getenv("DEPLOYGRID_BROKEN") == "true":
        raise HTTPException(status_code=503, detail="Controlled readiness failure")
    return {"status": "ok"}


@app.get("/health/drill", include_in_schema=False)
def readiness_drill():
    """A controlled development-only probe for operators testing push-based recovery."""
    if os.getenv("DEPLOYGRID_ENVIRONMENT") != "development":
        raise HTTPException(status_code=404)
    raise HTTPException(status_code=503, detail="Development readiness drill")


@app.get("/version")
def version():
    return {"commit": os.getenv("DEPLOYGRID_SHA", "unversioned")}
