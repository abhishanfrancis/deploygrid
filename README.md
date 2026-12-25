<div align="center">
  <img src="docs/assets/logo.svg" width="62" alt="DeployGrid infrastructure grid">
  <h1>DeployGrid — Automated Cloud Deployment & DevOps Platform</h1>
  <p><a href="https://github.com/abhishanfrancis/deploygrid/actions/workflows/checks.yml"><img alt="Platform checks" src="https://github.com/abhishanfrancis/deploygrid/actions/workflows/checks.yml/badge.svg?branch=feat%2Fdeploygrid-mvp"></a></p>
  <p><strong>Build. Deploy. Scale.</strong></p>
  <p>Follow a commit from its build to a healthy endpoint, inspect a failed release and restore a verified image in Kubernetes.</p>
  <p><img alt="Next.js 16" src="https://img.shields.io/badge/Next.js-16-111827"> <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-087e73"> <img alt="Kubernetes" src="https://img.shields.io/badge/Kubernetes-Kind-326ce5"> <img alt="Trivy" src="https://img.shields.io/badge/Scan-Trivy-167656"> <img alt="Terraform" src="https://img.shields.io/badge/IaC-Terraform-6347af"></p>
  <p><a href="docs/assets/demos/deployment-demo.mp4">Watch the 64-second demo</a> · <a href="docs/local-setup.md">Setup</a> · <a href="docs/architecture.md">Architecture</a> · <a href="docs/testing.md">Evidence</a> · <a href="docs/api-reference.md">API</a> · <a href="docs/portfolio.md">Interview demo</a></p>
</div>

![DeployGrid dashboard showing observed builds, failures and verified recovery](docs/assets/screenshots/dashboard.png)

**Verified from GitHub to Kubernetes.** The [first healthy hosted release](https://github.com/abhishanfrancis/deploygrid/actions/runs/51674853752) passed its tests and Trivy checks, published to GHCR and served the expected revision on Kind. In the [recovery drill](https://github.com/abhishanfrancis/deploygrid/actions/runs/51735843813), GitHub published a second digest. Kubernetes rejected its HTTP 503 probe. DeployGrid reapplied the verified digest, checked health and confirmed the previous revision at `/version`. [View the operator evidence](docs/testing.md#hosted-recovery).

## Overview

DeployGrid gives a developer or a small team a single place to answer three release questions. Which revision is running? Which checks let it through? What happened when it failed? A project binds a reviewed repository branch to a Dockerfile, an environment and a dedicated Kubernetes namespace. Release records link the source revision, scan counts, container digest, health result and rollback history.

The console runs on the operator’s workstation. Connected repositories use GitHub Actions for builds and GHCR for images. A second, explicitly enabled route exercises the bundled FastAPI sample locally using Docker, Trivy and Kind. Screens labeled Local pipeline use the Kind registry. The connected development project uses GitHub Actions and GHCR.

## Features and verification

| Capability | Implementation | Verification |
|---|---|---|
| Access | Single operator, expiring cookie sessions, origin checks and activity records | Tested auth rejection, live sign-in and logout |
| GitHub | Trusted repository and branch selection, push monitoring, run tracking, step polling and logs | Real push ingestion, job steps, artifact downloads and log retrieval passed. The connected token lacks write access for manual dispatch and cancellation. |
| Container security | Source secret scan, pinned build dependencies, image policy and digest capture | Local image had zero critical or high findings, five medium and one low |
| Delivery | Kind rollout, readiness and liveness, health checks, version check in the browser suite | Verified local releases and GitHub-hosted images on Kind |
| Recovery | Automatic restoration and manual redeployment by digest | Verified both paths |
| Operations | Searchable pipeline and pod logs, monitoring, mobile dashboard, environment policy | Real replicas and HTTP health. CPU and memory require Metrics Server |
| GitHub Actions and GHCR | [Release workflow](.github/workflows/deploygrid.yml) and [platform checks](.github/workflows/checks.yml) | Hosted tests and web build passed. Published two scanned images and verified automatic recovery. [See both digests](docs/testing.md#hosted-recovery) |
| Azure Container Apps | Terraform environment, application, logging and ingress | Local Terraform checks passed. Cloud verification awaits credentials and budget approval |

[View the published code](https://github.com/abhishanfrancis/deploygrid) · [Platform checks](https://github.com/abhishanfrancis/deploygrid/actions/workflows/checks.yml) · [Connect a trusted repository](docs/github-onboarding.md)

## Architecture

```mermaid
flowchart LR
    Web[Next.js console] --> API[FastAPI and SQLite]
    API -->|dispatch and poll| GH[GitHub Actions]
    GH -->|tests and Trivy pass| GHCR[GHCR]
    API -->|verified artifact| Worker[Local deployment worker]
    Worker -->|immutable digest| Cluster[Kind]
    Cluster -->|image pull| GHCR
    Cluster -->|readiness and HTTP| Worker
    Worker -->|evidence and recovery| API
    Sample[Bundled trusted sample] -->|local Docker and Trivy| Registry[Private Kind registry]
    Registry --> Cluster
```

The worker checks the workflow identity, commit, named stages and scan report before accepting an image. After Kubernetes reports readiness, the worker requests the project’s health path over a loopback forward. On failure, the worker rolls back to the most recent verified image and repeats both checks. [System, CI, lifecycle, networking, rollback and database diagrams](docs/architecture.md)

## Stack

| Technology | Role | Job |
|---|---|---|
| Next.js App Router, TypeScript, Tailwind, Lucide, Inter | Web | Responsive console, same-origin proxy and forms |
| React Hook Form, Zod, TanStack Query, Recharts | Client | Validation, refresh, navigation and history charts |
| Python 3.11, FastAPI, Pydantic, HTTPX | API | Authentication, contract validation and GitHub calls |
| SQLAlchemy, SQLite | Persistence | Project policy, snapshots, run history and audit events |
| GitHub Actions, Docker, Compose, GHCR | CI and registry | Tests, Dockerfile packaging, publication and standalone preview |
| Trivy | Policy | Source secret detection and image vulnerability reports |
| Kind, kubectl | Local target | Digest rollout, probes, application logs and recovery |
| Terraform, AzureRM | Cloud path | Azure Container Apps and Log Analytics configuration |
| Pytest, Playwright | Verification | Policy, API, worker, sample and browser checks |

## Use case

A team lets a protected development branch publish when the bundled service changes. GitHub Actions tests that commit and scans the exact image before pushing it. DeployGrid reads the result and applies the verified digest from a laptop. If the candidate returns a readiness error the previous replica can keep serving. The operator inspects both digests in the journal, checks the application commit and fixes the probe or source before the next push.

## Screenshots

[Hosted release and GHCR digest](docs/assets/screenshots/github-success.png) · [Automatic rollback after failed readiness](docs/assets/screenshots/github-recovery.png)

These are live Playwright captures. The connection screen masks the account name. [Watch 64 seconds of actual browser footage](docs/assets/demos/deployment-demo.mp4) showing read-only GitHub onboarding, followed by local delivery and verified recovery. The public repository selection and saved project used a separate local onboarding database. No code from that repository ran on the workstation.

| Workspace | Delivery | Operations |
|---|---|---|
| [Landing page](docs/assets/screenshots/landing-page.png) | [Readiness check in progress](docs/assets/screenshots/deployment-progress.png) | [Monitoring](docs/assets/screenshots/monitoring.png) |
| [Repository connection (identity masked)](docs/assets/screenshots/repository-connection.png) | [Successful digest](docs/assets/screenshots/deployment-success.png) | [Trivy image findings](docs/assets/screenshots/security-scan.png) |
| [Create project with a real GitHub branch](docs/assets/screenshots/create-project.png) | [Deployment history](docs/assets/screenshots/deployment-history.png) | [Failed registry publication](docs/assets/screenshots/deployment-failed.png) |
| [Project detail](docs/assets/screenshots/project-details.png) | [Pipeline journal](docs/assets/screenshots/deployment-logs.png) | [Verified recovery](docs/assets/screenshots/rollback.png) |
| [Mobile dashboard](docs/assets/screenshots/mobile-dashboard.png) | [Dashboard](docs/assets/screenshots/dashboard.png) | [Demo script](docs/portfolio.md) |

<details>
<summary>Follow the readiness failure and recovery in the console</summary>

![Live deployment waiting for verification](docs/assets/screenshots/deployment-progress.png)

![Failed readiness and the worker restoring the verified digest](docs/assets/screenshots/rollback.png)
</details>

## Getting started

Use a clean trusted Git checkout. The [PowerShell setup guide](docs/local-setup.md) covers prerequisites, cloning, credentials, Docker and the exact directory for each command. Install Node.js 24, pnpm, Python 3.11, Docker Desktop, Kind, kubectl and Trivy. For an existing setup skip configuration generation and cluster creation. SQLite initializes at startup.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r apps/api/requirements.txt
pnpm --dir apps/web install --frozen-lockfile
.venv/Scripts/python scripts/configure.py --local-sample
kind create cluster --name deploygrid --config infrastructure/kubernetes/kind.yaml
.venv/Scripts/python -m uvicorn grid.main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```
In a second terminal, run the production console:

```powershell
pnpm --dir apps/web build
pnpm --dir apps/web start --hostname 127.0.0.1 --port 3000
```
From the same repository root in a third terminal, run the sample. Let each command reach its final state before starting the next.

```powershell
.venv/Scripts/python -m scripts.local_release
.venv/Scripts/python -m scripts.local_release --broken
```

Open [DeployGrid](http://127.0.0.1:3000). Use the local username and generated password in the ignored `.env`. In **Monitoring**, open the sample URL, then check `/health` and `/version`. Configure [GitHub](docs/github-onboarding.md) only for repositories you trust.

## Configuration

Use [the example](.env.example) to configure the API. Keep private values in a protected file outside source control. Examples reflect a trusted local workstation. The actual release branch should match the checkout.

| Variable | Purpose | When needed | Example |
|---|---|---|---|
| `DEPLOYGRID_USERNAME` | Single admin login | Yes | `admin` |
| `DEPLOYGRID_PASSWORD` | Private password of at least 12 characters | Yes | `<generated>` |
| `DEPLOYGRID_GITHUB_TOKEN` | Fine-grained GitHub API token, never exposed in browser requests | Connected builds | `<server secret>` |
| `DEPLOYGRID_REPOS` | Trusted owner/repository pairs, comma-separated | Connected builds | `abhishanfrancis/deploygrid` |
| `DEPLOYGRID_BRANCHES` | Trusted exact branches, comma-separated | Connected builds | `feat/deploygrid-mvp` |
| `DEPLOYGRID_DB` | SQLite file in a private local directory | Default | `sqlite:///deploygrid.db` |
| `DEPLOYGRID_WORKFLOW` | Reviewed Actions filename | Default | `deploygrid.yml` |
| `DEPLOYGRID_ORIGINS` | Browser origins for state changes | Default | `http://localhost:3000,http://127.0.0.1:3000` |
| `DEPLOYGRID_SECURE_COOKIE` | Require HTTPS for session cookie | HTTPS | `false` |
| `DEPLOYGRID_ALLOW_PRODUCTION` | Enable manually confirmed production requests | Optional | `false` |
| `DEPLOYGRID_POLL_SECONDS` | GitHub polling interval in seconds, minimum 5 | Default | `10` |
| `DEPLOYGRID_CONTEXT` | Dedicated Kind context | Default | `kind-deploygrid` |
| `DEPLOYGRID_TIMEOUT_SECONDS` | Seconds per rollout, 5 to 900. Use 25 for the failure drill | Default | `90` |
| `DEPLOYGRID_PULL_SECRET` | Existing registry pull secret in the project namespace | Private GHCR | `<secret name>` |
| `DEPLOYGRID_LOCAL_SAMPLE` | Enable local execution of the bundled sample | Local exercise | `false` |
| `DEPLOYGRID_BLOCK_AT` | Reject this severity and above in the sample. Use critical, high, medium or low | Default | `high` |

The browser proxy accepts `API_ORIGIN` at build time, default `http://127.0.0.1:8000`. A private package needs a namespace-scoped pull secret. [Registry setup](infrastructure/kubernetes/README.md) · [GitHub workflow variables](docs/github-onboarding.md) · [Azure inputs](docs/azure-deployment.md)

## Azure deployment

Terraform prepares a digest-pinned Azure Container App, a managed environment and Log Analytics. A single continuously active 0.25 vCPU and 0.5 GiB replica for 720 hours would cost an estimated $19.44 in compute at the documented East US consumption rates before grants. Logs, bandwidth and requests can add charges. The default permits scale to zero. Obtain budget and change approval before any paid operation. [Authentication, cost assumptions, provisioning, verification and cleanup](docs/azure-deployment.md)

## API

The frontend forwards versioned requests to FastAPI. Authenticate with `POST /api/v1/auth/login` and reuse the returned HTTP-only cookie. Open the [interactive Swagger UI](http://127.0.0.1:8000/docs) on the API host. The [reference](docs/api-reference.md) includes mutation examples and common failure responses.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
# {"status":"ok"}
```

## Verification and performance

The final combined Pytest run passed **57 tests**. Playwright completed authenticated browser checks including a real deploy, failure drill, version check and manual restore in the local console. The first local registry publication failed and remains visible. The benchmark window covers seven attempts. A separate recording and a final manual restore brought the total to ten. Three local drills restored service. The connected GitHub project has a separate [three-run history](docs/testing.md#hosted-recovery). See [test scope, regressions and reproduction](docs/testing.md).

| Measurement | Observed result |
|---|---|
| Cached healthy release | 15.32 s end to end, 1.36 s build and 0.27 s image scan |
| Benchmark HTTP 503 drill | 34.11 s overall, 0.87 s from rollback decision to verification |
| API and sample P95 | 5.51 ms for the project list, 9.30 ms for sample health |
| Seven-run benchmark | 4 successes including two manual restorations, 2 deliberate failures restored and 1 failed registry push |

[Full methodology and limitations](docs/benchmarks.md) · [Browser tests](tests/e2e) · [Troubleshooting](docs/troubleshooting.md)

## Security

The operator’s machine owns the cluster and credentials. Connected repositories require an explicit allowlist, fixed workflow and reviewed branch. The API uses server-side credentials, opaque sessions, production confirmation and bounded masked logs. The optional local sample executes only the trusted checkout. The worker applies a controlled workload template. Keep this single-workspace MVP on loopback. [Threat model](docs/security.md) · [Report a vulnerability](SECURITY.md)

## Repository structure

```text
.github/workflows/             release pipeline and pull request checks
apps/api/                      authenticated REST API, worker, schemas and tests
apps/web/                      responsive console, app router and UI components
examples/sample-app/           FastAPI workload, tests and Dockerfile
infrastructure/kubernetes/     cluster config, restricted manifest and GHCR helper
infrastructure/terraform/      Container Apps module and locked AzureRM provider
scripts/                       configuration, scan policy, delivery and measurements
tests/                         scan-policy checks and live browser scenarios
docs/                          operating guides, diagrams and evidence
```

## Engineering decisions

GitHub-hosted builds separate connected source execution from privileged cluster access. Kind provides actual rolling updates on a student budget. SQLite keeps the workspace portable. Polling avoids exposing an inbound webhook on a laptop. Recovery needs one known healthy release, so a first failed deployment requires operator intervention. [Trade-offs](docs/engineering-decisions.md) · [Workflow contract](docs/contract.md)

## Roadmap

Future iterations could add signed provenance, Argo CD reconciliation, a dedicated metrics service, preview environments and identity-based approvals. Multi-cloud support, shared workspaces, cost forecasting and assisted troubleshooting require additional access controls and operational testing.

**Author** · Abhishan Francis

[Case study and CV bullets](docs/portfolio.md) · [Contribution guide](CONTRIBUTING.md) · [Progress](docs/progress.md) · [Release notes](CHANGELOG.md)
