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


@app.get("/version")
def version():
    return {"commit": os.getenv("DEPLOYGRID_SHA", "unversioned")}
