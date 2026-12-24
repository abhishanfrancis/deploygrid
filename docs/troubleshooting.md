# Troubleshooting DeployGrid

Start in the affected deployment's journal. Record the project UUID, release SHA, image digest, failing stage, timestamp and any Actions run ID. Keep raw pod output private. Omit credentials, session cookies and signed download links from bug reports.

## Startup and authentication

| Symptom | Check and action |
| --- | --- |
| Sign-in returns 502 or cannot reach the API | Open [API health](http://127.0.0.1:8000/api/v1/health), then [the same route through Next.js](http://localhost:3000/api/v1/health). If only the proxy fails, check `API_ORIGIN` in the frontend process. The default is `http://127.0.0.1:8000`. Restart Next.js after changes and rebuild if using a production build. |
| Startup rejects configuration | Create a local `.env` from [the example](../.env.example). Use a unique `DEPLOYGRID_PASSWORD` of at least 12 characters. Launch the API from the repository root. Check the repository allowlist, workflow filename and integer timeout values. |
| Database appears empty, locked or stale | Confirm the working directory and `DEPLOYGRID_DB`. Relative SQLite paths resolve from the process working directory. Use the same root and database for the API and local delivery script. Run one API worker. Avoid changing the database during an active rollout. Back up the database before schema maintenance. |
| Login succeeds then immediately returns 401 | Use one browser hostname consistently. A restart invalidates in-memory sessions. Sign in again. Use secure cookies over HTTPS and check whether the local test URL uses plain HTTP. |
| Writes return 403, 415 or 429 | Use the web origin listed in `DEPLOYGRID_ORIGINS`, match the exact protocol, hostname and port, and send JSON. After repeated failed sign-ins wait one minute. Production requires server authorization and explicit confirmation. |
| Dependency install fails | Use the Python virtual environment and install the pinned API requirements. In `apps/web`, match the package manager in `package.json` and run `pnpm install --frozen-lockfile`. Resolve any dependency/lockfile mismatch in the source branch. |

## Repository and Actions delivery

**Empty list, 401, 403 or 404.** Check the Settings connection. Configure `DEPLOYGRID_GITHUB_TOKEN` on the API host and check expiry, organization approval, SSO and repository access. Set `DEPLOYGRID_REPOS` to the exact comma-separated owner/repository names and `DEPLOYGRID_BRANCHES` to reviewed branch names. The token needs repository contents read access and Actions read/write access for dispatch and cancellation. Keep credentials out of the browser. Restart the single API process after changing settings.

**Workflow dispatch rejected or missing a run ID.** Confirm that [the workflow](../.github/workflows/deploygrid.yml) exists on the default branch, supports `workflow_dispatch` and matches `DEPLOYGRID_WORKFLOW`. Verify the selected branch, file paths and repository Actions policy. Inspect Actions for an existing dispatch before retrying. [GitHub manual workflow requirements](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)

**Push skipped or ignored.** Check the workflow's path filters and repository variables `DEPLOYGRID_AUTO`, `DEPLOYGRID_BRANCH` and `DEPLOYGRID_ENVIRONMENT`. The project also needs automatic delivery enabled before the push and a matching environment. The worker polls for recent matching heads and skips stale commits. Production requires manual authorization.

**Verification blocked after a workflow run.** Inspect the original run's conclusion, build and scan steps, package write permissions and release artifact. Verify its repository, branch, SHA, workflow path and exact image digest. A branch change between selection and dispatch can invalidate the release. Use a fresh dispatch for the desired commit. Keep the digest, source and scan checks enabled. During execution, use Actions for live output. Dashboard workflow logs depend on completed, retained GitHub logs.

## Local sample and Docker Desktop

The trusted local path is limited to `local/sample-app`. Use the default project settings for `sample-app`, `DEPLOYGRID_LOCAL_SAMPLE=true`, `DEPLOYGRID_CONTEXT=kind-deploygrid` and the bundled Dockerfile. Review and commit intended changes under `examples/sample-app` and `scripts/scan.py` before a release. A recovery drill requires a prior successful release. A project name collision or an active release also blocks dispatch.

Run these diagnostics from the same shell and Docker context as the worker. The registry may be absent before the first local build.

```powershell
docker version
kind get clusters
kubectl --context kind-deploygrid get nodes
docker network inspect kind --format '{{range .Containers}}{{println .Name}}{{end}}'
docker port kind-registry
```

- **Docker socket or named pipe inaccessible.** Start Docker Desktop in Linux-container mode. Confirm the Docker client can reach the server under the same user account as the API. Verify the single node is named `deploygrid-control-plane` and belongs to the `deploygrid` cluster.
- **Registry connection refused on localhost.** The Windows host, Docker Desktop daemon and Kind node have separate loopback interfaces. Use [the local release script](../scripts/local_release.py) from the repository root via `python -m scripts.local_release`. It transfers the scanned archive to the node, imports it with `ctr` in the `k8s.io` namespace, then pushes and pulls the digest inside the Docker `kind` network using `kind-registry:5000`. A direct host-side push to localhost bypasses that path. The registry speaks plain HTTP and must stay isolated on the trusted local network.
- **Registry missing or stopped.** The script creates the dedicated container on first use. If a container with the same name exists, verify its ownership, network and private port bindings before starting it. Empty `docker port` output is normal for the internal-only registry. The registry and the node must both appear on the `kind` network. Check for collisions before making changes. The script rejects public bindings.
- **Scan stalls or blocks publication.** Check the operator terminal, Docker daemon access and Trivy availability on PATH. Trivy needs access to vulnerability database registries and write access to the cache. Distinguish a database download error from actual findings. Resolve findings in the pinned image or dependencies and rerun. Review `DEPLOYGRID_BLOCK_AT` against the intended policy.

## Kubernetes health and recovery

Copy the actual namespace from the deployment journal. The following read-only checks identify pull failures, pending resources and probe errors. Raw diagnostic output can include application data.

```powershell
$ns = Read-Host "Project namespace starting with dg-"
kubectl --context kind-deploygrid -n $ns get deployment,service,pods
kubectl --context kind-deploygrid -n $ns describe pods -l app=app
kubectl --context kind-deploygrid -n $ns get events --sort-by=.metadata.creationTimestamp
kubectl --context kind-deploygrid -n $ns logs -l app=app --tail=50 --timestamps
```

| Symptom | Check and action |
| --- | --- |
| `ImagePullBackOff` | Match the digest to the journal. For private GHCR, check the package account, secret name and namespace using the [pull-secret guide](../infrastructure/kubernetes/README.md). For a local release, verify the digest was pulled into the same single node. Check registry reachability if the node was replaced. |
| Pending, denied or crash-looping pod | Check cluster capacity and pod events. Images must run as a numeric non-root user with a read-only root filesystem. Use `/tmp` for temporary writes. Inspect resource limits before changing them. |
| Readiness or verification failure | Confirm the application listens on the configured container port on all interfaces, and the health path returns HTTP 2xx without authentication or redirection. The controlled local fault returns 503. Check the journal for the exact failing pod. Increase `DEPLOYGRID_TIMEOUT_SECONDS` only after diagnosing a slow rollout. |
| Dashboard shows missing metrics or stale link | CPU and memory require a working Kubernetes metrics API. Check cluster access and readiness first. Open Monitoring to refresh the temporary loopback port after the worker or pod restarts. The URL is local to the worker host. |
| Worker interrupted during deployment | Check cluster state and any associated Actions run. The worker marks interrupted local mutations failed to avoid repeating changes on restart. Compare the active immutable image with deployment history before attempting recovery. |
| Rollback unavailable or failed | Check for a prior successful, trusted deployment with an accessible digest and working probes. Review both the initial and recovery errors. Restore a known healthy release from history, with production confirmation where required, then verify application health and version. Application rollback leaves database and external state intact. |
| Project deleted but workload remains | Project deletion removes tracking records. Inspect the deployment namespace independently. Obtain explicit approval before removing workloads, namespaces, persistent data or a shared cluster. |

For Azure image, subscription, cost or cleanup issues, follow the [Azure runbook](azure-deployment.md). Keep the original Terraform state and reviewed image digest available for diagnosis.
