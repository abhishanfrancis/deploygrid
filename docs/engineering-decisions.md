# Engineering decisions

## Separate remote builds from local cluster access

GitHub Actions executes tests, source scanning, Docker builds, image scanning and publication for connected repositories. The local API reads Actions metadata and release artifacts, then applies a fixed Kind workload by digest. This lets a laptop deploy a hosted build with outbound GitHub API requests while keeping the Kubernetes control plane private. The operator must keep the workspace online during delivery and provide access to the registry.

The bundled sample has a second route for offline development and recovery drills. It uses local Docker, Trivy, an internal registry, a single Kind node and the same release validation and rollout code. Its pipeline can require network access to fetch dependencies, images and scan data. The special repository `local/sample-app` identifies these records. A sample run verifies only the local path. Hosted workflow dispatch, Actions polling and GHCR publication require separate credentials and a connected repository. [Local pipeline](../scripts/local_release.py) · [Workflow](../.github/workflows/deploygrid.yml)

## Correlate work before touching the cluster

A manual request captures the allowed branch head, project configuration and a request ID. Dispatch returns the GitHub workflow run ID. The worker checks the observed workflow against that snapshot. A branch update between the initial read and dispatch can cause rejection. Inspect the run, review the latest head and dispatch a fresh request. The accepted identity is tied to the first attempt. [GitHub workflow dispatch](https://docs.github.com/en/rest/actions/workflows)

For automatic delivery the workflow requires matching repository variables and push paths. The project must enable automatic delivery and match the branch, environment and Dockerfile. The worker selects the latest eligible push after the watch window starts and checks its SHA against the current head. This favors the latest release over replaying intermediate commits after downtime. Changing delivery configuration resets the watch window. Polling avoids a public webhook endpoint. The trade-offs are GitHub API usage, a bounded lookback and delayed observations while another rollout runs.

## Persist a small serial queue

FastAPI handles authenticated HTTP requests. A single worker thread processes projects serially and shares a lock with API writes. Only one deployment per project may be active. Long rollout operations occur between database transactions. A slow build or rollout can delay other project updates. Run one API process per database. Horizontal scaling would require shared session storage, durable job leases and independent workers.

SQLite stores projects, deployment snapshots, journals, scan summaries, verified releases and audit events. Relational keys connect projects to deployment history. A project/run uniqueness constraint avoids repeated ingestion. JSON snapshots preserve the build settings used at deployment time. SQLite keeps local startup simple. Its schema version guard and additive audit migration use SQLite-specific pragmas. Moving to PostgreSQL requires a migration path and coordination changes. Protect and back up the database before upgrading. [Storage models](../apps/api/grid/db.py)

The worker resumes polling correlated Actions runs after a restart. It marks interrupted local mutations and active records missing workflow IDs as failed. Compare the actual workload and Actions history before retrying. The API and GitHub cannot atomically commit a dispatch together. A timeout during dispatch can leave a remote run without a local correlation. [Worker recovery](../apps/api/grid/worker.py)

## Verify every image change

Publication records the immutable image digest. The worker accepts a matching release only after the required workflow stages succeed and the scan policy passes. Kind supplies a real rolling update, readiness probes and Kubernetes events on a development machine. Each project receives a namespace derived from its UUID. The environment selects a project configuration and confirmation policy within that cluster. Azure infrastructure is a separately operated path. The dashboard target is Kind.

The worker applies the Service and Deployment, waits for rollout completion, compares the live desired image with the requested digest and checks the health endpoint through a loopback service tunnel. The HTTP client requires a 2xx response and does not follow redirects. A successful release requires these checks together. The service URL belongs to the current port-forward process and may change after a restart. [Cluster integration](../apps/api/grid/cluster.py)

## Recover with a known release

After an application rollout or readiness failure, the worker attempts to reapply the latest eligible verified release with its saved port and probe path. It runs the same rollout and HTTP checks again. A verified restoration yields `ROLLED_BACK` while retaining the failure and a link to the prior deployment. A missing, inaccessible or unhealthy fallback can leave the attempt `FAILED`. A pre-publication rejection stops before the workload changes.

An operator can also select a previous successful release. This creates a new deployment using the stored digest and settings. It skips build and publication. Restoration depends on the registry retaining that digest. Database schema migrations, external storage and other application state require a separate recovery plan.

## Show evidence with its limits

DeployGrid records local stage messages and retrieves Actions step status while jobs are active. Completed Actions logs depend on access and retention. Runtime logs describe the current workload. Monitoring checks Kubernetes readiness and live HTTP health, with a short cache to limit repeated subprocesses. CPU and memory depend on available cluster metrics and one unambiguous pod. Historical graphs derive from recorded deployments. Unavailable measurements stay empty.

The audit table records accepted API changes independently of deployment outcomes. It supports one operator's troubleshooting. Independent identities, approval chains, immutable remote audit storage and a dedicated metrics backend remain future work. [API reference](api-reference.md) · [Security model](security.md)
