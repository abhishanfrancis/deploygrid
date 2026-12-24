# Release contract

This document describes the connected-repository interface. See [REST API](api-reference.md) for browser endpoints and [onboarding](github-onboarding.md) for permissions. The workflow and API must agree on these values.

- Workflow file `.github/workflows/deploygrid.yml`. On manual dispatch provide the exact trusted branch ref, UUID `request_id`, relative `dockerfile`, Boolean `broken` and `environment`. The default branch must carry the dispatch definition. The run title is `DeployGrid <request_id>`. For pushes use `DeployGrid <sha>`.
- The API correlates dispatch to a numeric `workflow_run_id`. It checks the event, source, branch, SHA, workflow, attempt and display title. Preserve ordered job step names `Test`, `Source scan`, `Build`, `Scan` and `Publish`.
- The successful run must contain one unexpired `release` artifact with `release.json`. Include fields `sha`, `image`, `digest`, `broken`, `environment`, `dockerfile` and `scan`. Expected image name is `ghcr.io/owner/repo` in lowercase. The digest has a SHA-256 prefix and 64 lowercase hex characters. The image reference is resolved only by digest at rollout.
- Scan contains the integer counts critical, high, medium and low, plus the Boolean policy field passed. All required steps must succeed, the workflow must finish successfully, passed must be true and the critical count must be zero. A rejected image can upload `scan/scan.json` for diagnostics. See [schema](../apps/api/grid/schema.py) and [workflow](../.github/workflows/deploygrid.yml).
- Kind uses only the worker's allowlisted image and the approved project port and health path. The manifest is local to the worker. GitHub artifacts cannot supply raw Kubernetes resources or commands.
- The opt-in `local/sample-app` exercise uses an operator-controlled checkout, its own fixed registry, the same scan fields and same digest verifier. Its records have a null workflow run ID. Deployment journals and cluster data are real.
